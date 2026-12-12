"""训练手绘识别模型（TensorFlow / Keras），导出给游戏用。

    python tools/train_model.py                      # 默认：每类 4 万张，最多 25 轮
    python tools/train_model.py --per-class 80000    # 数据更多，更准，更慢
    python tools/train_model.py --quick              # 冒烟测试：每类 2000 张、1 轮，确认环境没问题

数据：data/quickdraw/numpy_bitmap/{类别}.npy（python tools/download_quickdraw.py --bitmaps 下载）
类别：game/recognition/__init__.py 的 ALL_CATEGORIES（全部卡牌 + 遗物），以后加了新卡重新跑一遍即可。

模型（约 16 万参数，28x28 灰度输入）：
    [数据增强：随机旋转 / 平移 / 缩放，只在训练时生效]
    Conv32-BN-ReLU  Conv32-BN-ReLU  MaxPool      28 -> 14
    Conv64-BN-ReLU  Conv64-BN-ReLU  MaxPool      14 -> 7
    Conv128-BN-ReLU                              7x7
    GlobalAveragePooling -> Dropout -> Dense128-ReLU（特征 embedding）-> Dropout -> Dense(类别数)

输出（models/weights/）：
    doodle_cnn.npz        游戏读取的权重：BN 折叠进卷积，纯 numpy 推理（models/numpy_cnn.py），游戏端不需要 TensorFlow
                          另含相似度校准：每类的特征中心 + lo/hi（和模板识别器同样的校准方法）
    doodle_cnn.keras      完整 Keras 模型（TF 2.10 下为 .h5），继续训练 / 分析用
    train_report.json     准确率、各类别准确率、最容易混淆的类别、训练曲线
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "models"))

from config import settings                                   # noqa: E402
from game.data.cards import cards_of                          # noqa: E402
from game.recognition import ALL_CATEGORIES                   # noqa: E402

BLOCKS = ((32, 32), (64, 64), (128,))      # 每组卷积的通道数；每组之后 2x2 池化（最后一组除外）
EMBED = 128                                # 特征向量维度（相似度用）
OUT = settings.MODELS / "weights"


# ================================================================ 数据
def load_data(cats, n_train, n_val, n_test, seed=0):
    """每个类别随机抽 n_train + n_val + n_test 张，互不重叠。返回 uint8 (N, 28, 28) 和标签。"""
    rng = np.random.default_rng(seed)
    parts = {"train": ([], []), "val": ([], []), "test": ([], [])}
    for ci, c in enumerate(cats):
        path = settings.QD_BITMAPS / f"{c}.npy"
        if not path.exists():
            sys.exit(f"缺少 {path}\n先运行：python tools/download_quickdraw.py --bitmaps")
        arr = np.load(path, mmap_mode="r")
        need = min(n_train + n_val + n_test, len(arr))
        idx = np.sort(rng.choice(len(arr), size=need, replace=False))   # 排序后读 memmap 更快
        data = np.asarray(arr[idx], dtype=np.uint8).reshape(-1, 28, 28)
        data = data[rng.permutation(len(data))]
        nv, nt = min(n_val, need // 10), min(n_test, need // 10)
        splits = {"val": data[:nv], "test": data[nv:nv + nt], "train": data[nv + nt:]}
        for k, v in splits.items():
            parts[k][0].append(v)
            parts[k][1].append(np.full(len(v), ci, dtype=np.int32))
        print(f"  {c:<12} {len(arr):>7} 张可用  ->  训练 {len(splits['train'])}  验证 {nv}  测试 {nt}")
    out = {}
    for k, (xs, ys) in parts.items():
        x, y = np.concatenate(xs), np.concatenate(ys)
        p = rng.permutation(len(x))
        out[k] = (x[p], y[p])
    return out


# ================================================================ 模型
def build_model(keras, num_classes: int, mixed: bool):
    L = keras.layers
    inp = keras.Input((28, 28, 1), name="bitmap")
    x = L.Rescaling(1.0 / 255, name="scale")(inp)               # 游戏端在 numpy 里自己除以 255
    x = keras.Sequential([
        L.RandomRotation(0.06, fill_mode="constant"),             # ±约 20°
        L.RandomTranslation(0.08, 0.08, fill_mode="constant"),
        L.RandomZoom((-0.12, 0.12), fill_mode="constant"),
    ], name="augment")(x)
    for bi, block in enumerate(BLOCKS):
        for li, f in enumerate(block):
            name = f"conv{bi}{li}"
            x = L.Conv2D(f, 3, padding="same", use_bias=False, name=name)(x)
            x = L.BatchNormalization(name=name + "_bn")(x)
            x = L.ReLU(name=name + "_relu")(x)
        if bi < len(BLOCKS) - 1:
            x = L.MaxPooling2D(2, name=f"pool{bi}")(x)
    x = L.GlobalAveragePooling2D(name="gap")(x)
    x = L.Dropout(0.25)(x)
    emb = L.Dense(EMBED, activation="relu", name="embed")(x)
    x = L.Dropout(0.3)(emb)
    logits = L.Dense(num_classes, name="logits", dtype="float32" if mixed else None)(x)
    return keras.Model(inp, logits, name="doodle_cnn"), keras.Model(inp, emb, name="doodle_embed")


# ================================================================ 导出（BN 折叠 -> npz）
def export_npz(model, cats, centroids, lo, hi, meta, path: Path):  # noqa: C901
    arch, w = [], {}
    for bi, block in enumerate(BLOCKS):
        for li, _ in enumerate(block):
            name = f"conv{bi}{li}"
            kernel = model.get_layer(name).get_weights()[0]                       # (3, 3, Cin, Cout)
            bn = model.get_layer(name + "_bn")
            gamma, beta, mean, var = bn.get_weights()
            s = gamma / np.sqrt(var + bn.epsilon)
            w[name + "_w"] = (kernel * s).astype(np.float32)
            w[name + "_b"] = (beta - mean * s).astype(np.float32)
            arch.append({"op": "conv", "k": name})
        if bi < len(BLOCKS) - 1:
            arch.append({"op": "pool"})
    arch.append({"op": "gap"})
    for name, relu in (("embed", True), ("logits", False)):
        kw, kb = model.get_layer(name).get_weights()
        w[name + "_w"], w[name + "_b"] = kw.astype(np.float32), kb.astype(np.float32)
        arch.append({"op": "dense", "k": name, "relu": relu})
    np.savez_compressed(path, arch=json.dumps(arch), categories=json.dumps(cats), centroids=centroids.astype(np.float32),
                        sim_lo=lo.astype(np.float32), sim_hi=hi.astype(np.float32), meta=json.dumps(meta), **w)


def calibrate(embed_model, x, y, num_classes):
    """特征中心 + 相似度校准（lo = 别的类别在本类上的中位数 ≈ 乱画，hi = 本类 85% 分位 ≈ 画得很好）。"""
    e = embed_model.predict(x[..., None], batch_size=1024, verbose=0)
    e /= np.linalg.norm(e, axis=1, keepdims=True) + 1e-9
    cen = np.stack([e[y == c].mean(0) for c in range(num_classes)])
    cen /= np.linalg.norm(cen, axis=1, keepdims=True) + 1e-9
    with np.errstate(all="ignore"):
        cos = e @ cen.T
    lo = np.array([np.median(cos[y != c, c]) for c in range(num_classes)])
    hi = np.array([np.percentile(cos[y == c, c], 85) for c in range(num_classes)])
    return cen, lo, hi


# ================================================================ 主流程
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--per-class", type=int, default=40000, help="每类训练张数（默认 40000）")
    ap.add_argument("--val", type=int, default=2000, help="每类验证张数")
    ap.add_argument("--test", type=int, default=2000, help="每类测试张数")
    ap.add_argument("--epochs", type=int, default=25)
    ap.add_argument("--batch", type=int, default=512)
    ap.add_argument("--lr", type=float, default=2e-3)
    ap.add_argument("--mixed-precision", action="store_true", help="混合精度（RTX 显卡更快）")
    ap.add_argument("--quick", action="store_true", help="冒烟测试：每类 2000 张、1 轮")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", type=Path, default=OUT, help="输出目录（默认 models/weights，游戏会自动读取）")
    a = ap.parse_args(argv)
    if a.quick:
        a.per_class, a.val, a.test, a.epochs = 2000, 300, 300, 1

    import tensorflow as tf
    keras = tf.keras
    gpus = tf.config.list_physical_devices("GPU")
    for g in gpus:
        try:
            tf.config.experimental.set_memory_growth(g, True)
        except (RuntimeError, ValueError):
            pass
    print(f"TensorFlow {tf.__version__}  GPU: {[g.name for g in gpus] or '没有（会用 CPU，慢很多）'}")
    if a.mixed_precision:
        keras.mixed_precision.set_global_policy("mixed_float16")
    tf.random.set_seed(a.seed)

    cats = list(ALL_CATEGORIES)
    C = len(cats)
    print(f"\n{C} 个类别，读取数据 {settings.QD_BITMAPS}")
    data = load_data(cats, a.per_class, a.val, a.test, a.seed)
    (xtr, ytr), (xva, yva), (xte, yte) = data["train"], data["val"], data["test"]
    print(f"训练 {len(xtr)}  验证 {len(xva)}  测试 {len(xte)}\n")

    model, embed_model = build_model(keras, C, a.mixed_precision)
    model.summary()
    steps = int(np.ceil(len(xtr) / a.batch)) * a.epochs
    opt = keras.optimizers.Adam(keras.optimizers.schedules.CosineDecay(a.lr, max(steps, 1), alpha=0.02))
    model.compile(optimizer=opt, loss=keras.losses.CategoricalCrossentropy(from_logits=True, label_smoothing=0.05),
                  metrics=["accuracy"])
    onehot = lambda y: keras.utils.to_categorical(y, C).astype(np.float32)   # noqa: E731
    t0 = time.time()
    hist = model.fit(xtr[..., None], onehot(ytr), validation_data=(xva[..., None], onehot(yva)),
                     epochs=a.epochs, batch_size=a.batch, shuffle=True, verbose=2,
                     callbacks=[keras.callbacks.EarlyStopping(monitor="val_accuracy", patience=4,
                                                              restore_best_weights=True)])
    print(f"训练用时 {(time.time() - t0) / 60:.1f} 分钟")

    # ---------------- 评估
    logits = model.predict(xte[..., None], batch_size=1024, verbose=0)
    pred = logits.argmax(1)
    acc = float((pred == yte).mean())
    per_class = {cats[c]: float((pred[yte == c] == c).mean()) for c in range(C)}
    conf = {}
    for t, p in zip(yte, pred):
        if t != p:
            conf[(cats[t], cats[p])] = conf.get((cats[t], cats[p]), 0) + 1
    worst = sorted(conf.items(), key=lambda kv: -kv[1])[:10]
    # 游戏里的真实情况：只在本角色的卡牌类别里选
    in_game = {}
    for owner in ("hunter", "mage"):
        cand = sorted({c.category for c in cards_of(owner)} & set(cats))
        ci = [cats.index(c) for c in cand]
        m = np.isin(yte, ci)
        sub = logits[m][:, ci]
        in_game[owner] = float((np.array(ci)[sub.argmax(1)] == yte[m]).mean())
    print(f"\n测试准确率（{C} 类全选）：{acc:.3f}")
    print("游戏里（只在本角色卡牌里选）：" + "  ".join(f"{k} {v:.3f}" for k, v in in_game.items()))
    print("各类别：" + "  ".join(f"{k} {v:.2f}" for k, v in sorted(per_class.items(), key=lambda kv: kv[1])))
    print("最容易混淆：" + "  ".join(f"{t}->{p} {n}" for (t, p), n in worst))

    # ---------------- 相似度校准 + 导出
    cen, lo, hi = calibrate(embed_model, xva, yva, C)
    out = a.out
    out.mkdir(parents=True, exist_ok=True)
    meta = {"test_acc": acc, "in_game_acc": in_game, "categories": C, "per_class_train": a.per_class,
            "epochs_run": len(hist.history["loss"]), "tf": tf.__version__,
            "trained": time.strftime("%Y-%m-%d %H:%M")}
    npz = out / "doodle_cnn.npz"
    export_npz(model, cats, cen, lo, hi, meta, npz)
    try:
        model.save(out / "doodle_cnn.keras")
        saved = out / "doodle_cnn.keras"
    except Exception:                                    # TF 2.10 不支持 .keras 格式
        model.save(out / "doodle_cnn.h5")
        saved = out / "doodle_cnn.h5"

    # ---------------- 校验：numpy 推理和 Keras 结果一致
    from numpy_cnn import NumpyCNN
    net = NumpyCNN(npz)
    n = min(512, len(xte))
    np_logits, np_emb = net.forward(xte[:n].astype(np.float32) / 255.0)
    diff = float(np.abs(np_logits - logits[:n]).max())
    agree = float((np_logits.argmax(1) == logits[:n].argmax(1)).mean())
    sims = net.similarity(np_emb)
    own = sims[np.arange(n), yte[:n]]
    print(f"\nnumpy 推理校验：最大误差 {diff:.2e}，预测一致 {agree:.3f}"
          f"（{'OK' if agree > 0.99 else '不一致！请把输出发给我'}）")
    print(f"本类相似度中位数 {np.median(own):.2f}（游戏“形似”：>=0.85 Spot On, >=0.60 True to Form, >=0.35 Recognizable）")

    report = dict(meta, per_class=per_class, confusions=[[t, p, n] for (t, p), n in worst],
                  numpy_max_diff=diff, numpy_agree=agree, history={k: [float(v) for v in vs] for k, vs in hist.history.items()})
    (out / "train_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n已导出：\n  {npz}   <- 把这个文件复制到游戏电脑的 models/weights/\n  {saved}\n  {out / 'train_report.json'}")


if __name__ == "__main__":
    main()
