"""Train the drawing classifier with Keras and export it for NumPy inference.

Prepare the bitmaps with python tools/download_quickdraw.py --bitmaps.
The default export replaces models/weights/doodle_cnn.npz. Use a separate
output directory for a trial run, e.g.

    python tools/train_model.py --quick --out training_runs/quick

The output directory also contains the Keras model and train_report.json.
"""
from __future__ import annotations

import argparse
import hashlib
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
from game.recognition import ALL_CATEGORIES, SCRIBBLE         # noqa: E402
from game.recognition.scribbles import make_scribbles         # noqa: E402

BLOCKS = ((32, 32), (64, 64), (128,))  # Filters per layer, with pooling between blocks.
EMBED = 128  # Embedding size for cosine similarity.
OUT = settings.MODELS / "weights"


def load_bitmaps(directory, category, count):
    path = Path(directory) / f"{category}.npy"
    if category == SCRIBBLE and not path.exists():
        return make_scribbles(count)
    if not path.exists():
        raise ValueError(f"Missing bitmap: {path}. Copy/download the full numpy_bitmap dataset first.")
    arr = np.load(path, mmap_mode="r", allow_pickle=False)
    if arr.dtype != np.uint8 or arr.ndim != 2 or arr.shape[1] != 784:
        raise ValueError(f"{path}: expected uint8 (N, 784), got {arr.dtype} {arr.shape}")
    if category == SCRIBBLE and len(arr) < count:
        return make_scribbles(count)
    if len(arr) < count:
        raise ValueError(f"{category}: need {count} images, only {len(arr)} available; reduce --per-class.")
    return arr


def sample_indices(arr, category, count, rng, seen):
    """Exclude duplicate images across classes and splits.

    Pass seen=None to reproduce the original sampling for schema 2 runs.
    """
    indices = rng.choice(len(arr), count, replace=False)
    if seen is None:
        return indices
    spares = None
    for pos, index in enumerate(indices):
        while True:
            digest = hashlib.blake2b(arr[index], digest_size=16).digest()
            if digest not in seen:
                seen.add(digest)
                indices[pos] = index
                break
            if spares is None:
                unused = np.ones(len(arr), dtype=bool)
                unused[indices] = False
                spares = iter(rng.permutation(np.flatnonzero(unused)))
            index = next(spares, None)
            if index is None:
                raise ValueError(f"{category}: need {count} unique images; reduce --per-class.")
    return indices


def load_data(cats, n_train, n_val, n_test, seed=0):
    """Build disjoint, shuffled splits of uint8 images (N, 28, 28) and integer labels."""
    rng = np.random.default_rng(seed)
    seen = set()
    parts = {"train": ([], []), "val": ([], []), "test": ([], [])}
    for ci, c in enumerate(cats):
        need = n_train + n_val + n_test
        arr = load_bitmaps(settings.QD_BITMAPS, c, need)
        idx = sample_indices(arr, c, need, rng, seen)
        data = arr[idx].reshape(-1, 28, 28)
        splits = {"train": data[:n_train], "val": data[n_train:n_train + n_val], "test": data[n_train + n_val:]}
        for k, v in splits.items():
            parts[k][0].append(v)
            parts[k][1].append(np.full(len(v), ci, dtype=np.int32))
        print(f"  {c:<12} {len(arr):>7} available  train {n_train}  val {n_val}  test {n_test}")
    del seen
    out = {}
    for k, (xs, ys) in parts.items():
        x, y = np.concatenate(xs), np.concatenate(ys)
        p = rng.permutation(len(x))
        out[k] = (x[p], y[p])
    return out


def build_model(keras, num_classes: int, mixed: bool):
    L = keras.layers
    inp = keras.Input((28, 28, 1), name="bitmap")
    x = L.Rescaling(1.0 / 255, name="scale")(inp)  # The game scales pixels before inference.
    x = keras.Sequential([
        L.RandomRotation(0.06, fill_mode="constant"),  # 0.06 of a full turn is 21.6 degrees.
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


def export_npz(model, cats, centroids, lo, hi, meta, path: Path):  # noqa: C901
    """Fold batch normalization into each convolution and save the inference layers."""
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
    """Estimate class centroids and cosine similarity bounds on the validation set.

    The lower bound is the median for other classes. The upper bound is
    the 85th percentile for examples of the target class.
    """
    e = embed_model.predict(x[..., None], batch_size=1024, verbose=0)
    e /= np.linalg.norm(e, axis=1, keepdims=True) + 1e-9
    cen = np.stack([e[y == c].mean(0) for c in range(num_classes)])
    cen /= np.linalg.norm(cen, axis=1, keepdims=True) + 1e-9
    with np.errstate(all="ignore"):
        cos = e @ cen.T
    lo = np.array([np.median(cos[y != c, c]) for c in range(num_classes)])
    hi = np.array([np.percentile(cos[y == c, c], 85) for c in range(num_classes)])
    return cen, lo, hi


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--per-class", type=int, default=40000, help="Training images per class (default 40000)")
    ap.add_argument("--val", type=int, default=2000, help="Validation images per class")
    ap.add_argument("--test", type=int, default=2000, help="Test images per class")
    ap.add_argument("--epochs", type=int, default=25)
    ap.add_argument("--batch", type=int, default=512)
    ap.add_argument("--lr", type=float, default=2e-3)
    ap.add_argument("--mixed-precision", action="store_true", help="Train with mixed float16 precision")
    ap.add_argument("--quick", action="store_true", help="Run one epoch with 2000 training images per class")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", type=Path, default=OUT, help="Export directory (default models/weights)")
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
    print(f"TensorFlow {tf.__version__}  GPU: {[g.name for g in gpus] or 'none (using CPU)'}")
    if a.mixed_precision:
        keras.mixed_precision.set_global_policy("mixed_float16")
    tf.random.set_seed(a.seed)

    cats = list(ALL_CATEGORIES)
    C = len(cats)
    print(f"\n{C} classes from {settings.QD_BITMAPS}")
    data = load_data(cats, a.per_class, a.val, a.test, a.seed)
    (xtr, ytr), (xva, yva), (xte, yte) = data["train"], data["val"], data["test"]
    print(f"Train {len(xtr)}  val {len(xva)}  test {len(xte)}\n")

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
    print(f"Training time: {(time.time() - t0) / 60:.1f} min")

    # Compare all labels first, then restrict predictions to each character's cards and scribble.
    logits = model.predict(xte[..., None], batch_size=1024, verbose=0)
    pred = logits.argmax(1)
    acc = float((pred == yte).mean())
    per_class = {cats[c]: float((pred[yte == c] == c).mean()) for c in range(C)}
    conf = {}
    for t, p in zip(yte, pred):
        if t != p:
            conf[(cats[t], cats[p])] = conf.get((cats[t], cats[p]), 0) + 1
    worst = sorted(conf.items(), key=lambda kv: -kv[1])[:10]
    in_game = role_accuracy(cats, logits, yte)
    print(f"\nTest accuracy ({C} classes): {acc:.3f}")
    print("Card accuracy by character (including false rejections): " + "  ".join(f"{k} {v:.3f}" for k, v in in_game.items()))
    print("Accuracy by class: " + "  ".join(f"{k} {v:.2f}" for k, v in sorted(per_class.items(), key=lambda kv: kv[1])))
    print("Most frequent errors: " + "  ".join(f"{t}->{p} {n}" for (t, p), n in worst))

    # Keep test examples out of similarity calibration.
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
    except Exception:  # Older Keras versions may require HDF5.
        model.save(out / "doodle_cnn.h5")
        saved = out / "doodle_cnn.h5"

    # Check the exported layers against Keras on the same test images.
    from numpy_cnn import NumpyCNN
    net = NumpyCNN(npz)
    n = min(512, len(xte))
    np_logits, np_emb = net.forward(xte[:n].astype(np.float32) / 255.0)
    diff = float(np.abs(np_logits - logits[:n]).max())
    agree = float((np_logits.argmax(1) == logits[:n].argmax(1)).mean())
    sims = net.similarity(np_emb)
    own = sims[np.arange(n), yte[:n]]
    print(f"\nNumPy vs Keras: max logit error {diff:.2e}, agreement {agree:.3f}"
          f" ({'OK' if agree > 0.99 else 'prediction mismatch'})")
    print(f"Median similarity to the true class: {np.median(own):.2f}")

    report = dict(meta, per_class=per_class, confusions=[[t, p, n] for (t, p), n in worst],
                  numpy_max_diff=diff, numpy_agree=agree, history={k: [float(v) for v in vs] for k, vs in hist.history.items()})
    (out / "train_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nExported:\n  {npz}  (game weights)\n  {saved}\n  {out / 'train_report.json'}")


def role_accuracy(categories, logits, labels):
    """Score real cards only, counting any false rejection as an error."""
    result = {}
    for owner in ("hunter", "mage"):
        names = {card.category for card in cards_of(owner)}
        ids = [i for i, name in enumerate(categories) if name in names]
        mask = np.isin(labels, ids)
        if mask.any():
            if SCRIBBLE in categories:
                ids.append(categories.index(SCRIBBLE))
            pred = np.asarray(ids)[logits[mask][:, ids].argmax(1)]
            result[owner] = float((pred == labels[mask]).mean())
    return result


if __name__ == "__main__":
    main()
