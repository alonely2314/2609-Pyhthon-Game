# 接入你的识别模型

游戏通过 `game/recognition/base.py` 里的 `Recognizer` 接口识别手绘图。
默认 `RECOGNIZER = "auto"` 优先加载 `models/weights/doodle_cnn.npz`，缺少权重时使用 `TemplateRecognizer`。两种识别器都支持随机涂鸦。

## 输入

| 方法 | 格式 | 对应数据集 |
|---|---|---|
| `drawing.to_bitmap(28)` | `(28, 28) uint8`，黑底白线，居中，四周留 1~2 像素 | `data/quickdraw/numpy_bitmap/*.npy` 的一行 `reshape(28, 28)` |
| `drawing.to_quickdraw()` | `[[[x...], [y...]], ...]`，对齐左上角、缩放到 0~255、RDP 简化 | `simplified/*.ndjson` 的 `"drawing"` |
| `drawing.strokes` | `[[(x, y, t毫秒), ...], ...]` 原始笔画 | 做笔顺 / RNN 模型时用 |

## 类别（模型标签）

| 角色 | 卡牌 → 类别 |
|---|---|
| 猎人 | 剑 `sword` · 步枪 `rifle` · 回旋镖 `boomerang` · 大炮 `cannon` · 圆盾 `wheel` |
| 法师 | 火 `campfire` · 电 `lightning` · 水 `rain` · 冰 `snowflake` · 云盾 `cloud` · 雪人 `snowman` |

完整标签见 `game.recognition.ALL_CATEGORIES`。15 种卡牌和 6 种遗物之后是第 22 类 `scribble`。角色的可选卡牌还包括商店和通用卡。

`predict(drawing, candidates)` 在牌组候选中保留涂鸦类别。它胜出时，画板提示重画，不出牌也不消耗行动值。遗物仍只有一次机会，涂鸦的形似度记为零，不能获得遗物。空画板仍提示先作画。若整个图案只有一笔，且简化后只剩两个端点（含单击产生的极短线段），直接判为涂鸦。有转折的单笔画照常交给识别器。

## 相似度 → 加成

`similarity` 决定“形似”一项（见 `game/drawing/quality.py`）：

| 相似度 | 评语 | 数值倍率 |
|---|---|---|
| ≥ 0.85 | 惟妙惟肖 | ×1.30 |
| ≥ 0.60 | 形神兼备 | ×1.15 |
| ≥ 0.35 | 略具其形 | ×1.00 |
| ≥ 0.24 | 勉强能认 | ×0.85 |
| < 0.24 | 认不出来，不出牌、不消耗行动值 | |

如果你的模型只输出 softmax 概率，可以直接不填 `similarity`（会用概率代替），
或者参考 `template_knn.py` 的做法：用留出样本把原始分数校准到 0~1。

## 训练数据

运行 `python tools/download_quickdraw.py --bitmaps` 准备卡牌和遗物的 Quick, Draw! 位图，并在本地生成涂鸦类别。详见 [数据说明](../data/README.md) 和 [训练说明](../WINDOWS_TRAINING.md)。
