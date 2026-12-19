# 手绘识别模型 · Drawing recognition models

游戏通过 `game/recognition/base.py` 里的 `Recognizer` 接口识别手绘图。
默认 `RECOGNIZER = "auto"` 优先加载 `models/weights/doodle_cnn.npz`，缺少权重时使用 `TemplateRecognizer`。两种识别器都支持随机涂鸦。

The game recognizes drawings through the `Recognizer` interface in `game/recognition/base.py`. With the default `RECOGNIZER = "auto"`, it loads `models/weights/doodle_cnn.npz` if available and falls back to `TemplateRecognizer` when the weights are missing. Both recognizers detect scribbles.

## 输入 · Inputs

| 方法 / Method | 格式 / Format | 对应数据集 / Dataset equivalent |
|---|---|---|
| `drawing.to_bitmap(28)` | `(28, 28) uint8`，黑底白线，居中，四周留 1~2 像素 / Centered white lines on black with a 1–2 pixel margin | `data/quickdraw/numpy_bitmap/*.npy` 的一行 `reshape(28, 28)` / One row reshaped with `reshape(28, 28)` |
| `drawing.to_quickdraw()` | `[[[x...], [y...]], ...]`，对齐左上角、缩放到 0~255、RDP 简化 / Top-left aligned, scaled to 0–255 and simplified with RDP | `simplified/*.ndjson` 的 `"drawing"` / The `"drawing"` field |
| `drawing.strokes` | `[[(x, y, t毫秒), ...], ...]` 原始笔画 / Raw strokes with timestamps in milliseconds | 做笔顺 / RNN 模型时用 / Stroke-order analysis or RNNs |

## 类别（模型标签） · Classes and model labels

| 角色 / Character | 卡牌 → 类别 / Card → class |
|---|---|
| 猎人 / Hunter | 剑 `sword` · 步枪 `rifle` · 回旋镖 `boomerang` · 大炮 `cannon` · 圆盾 `wheel` / Sword, rifle, boomerang, cannon, round shield (in label order) |
| 法师 / Mage | 火 `campfire` · 电 `lightning` · 水 `rain` · 冰 `snowflake` · 云盾 `cloud` · 雪人 `snowman` / Fire, lightning, water, ice, cloud shield, snowman (in label order) |

完整标签见 `game.recognition.ALL_CATEGORIES`。15 种卡牌和 6 种遗物之后是第 22 类 `scribble`。角色的可选卡牌还包括商店和通用卡。

See `game.recognition.ALL_CATEGORIES` for the full list. The 22nd class, `scribble`, follows 15 card classes and 6 relic classes. Characters can also choose shop cards and shared cards.

`predict(drawing, candidates)` 在牌组候选中保留涂鸦类别。它胜出时，画板提示重画，不出牌也不消耗行动值。遗物仍只有一次机会，涂鸦的形似度记为零，不能获得遗物。空画板仍提示先作画。若整个图案只有一笔，且简化后只剩两个端点（含单击产生的极短线段），直接判为涂鸦。有转折的单笔画照常交给识别器。

`predict(drawing, candidates)` keeps `scribble` among the deck candidates. If it wins, the canvas prompts you to redraw. You keep your card and action points. Relics allow one attempt only. A scribble scores zero likeness and earns no relic. An empty canvas prompts you to draw. A single stroke that simplifies to two endpoints, including a tiny line from a click, counts as a scribble immediately. Single strokes with bends go through normal recognition.

## 相似度 → 加成 · Similarity and bonuses

`similarity` 决定“形似”一项（见 `game/drawing/quality.py`）：

`similarity` determines the Likeness score in `game/drawing/quality.py`.

| 相似度 / Similarity | 评语 / Rating | 数值倍率 / Multiplier |
|---|---|---|
| ≥ 0.85 | 惟妙惟肖 / Lifelike | ×1.20 |
| ≥ 0.60 | 形神兼备 / Strong resemblance | ×1.10 |
| ≥ 0.35 | 略具其形 / Rough resemblance | ×1.00 |
| ≥ 0.24 | 勉强能认 / Barely recognizable | ×0.85 |
| < 0.24 | 认不出来，不出牌、不消耗行动值 / Unrecognizable. You keep your card and action points. | |

如果你的模型只输出 softmax 概率，可以直接不填 `similarity`（会用概率代替），
或者参考 `template_knn.py` 的做法：用留出样本把原始分数校准到 0~1。

If your model returns only softmax probabilities, omit `similarity` to use the probability directly. Alternatively, follow `template_knn.py` and calibrate raw scores to the 0–1 range using held-out samples.

## 训练数据 · Training data

运行 `python tools/download_quickdraw.py --bitmaps` 准备卡牌和遗物的 Quick, Draw! 位图，并在本地生成涂鸦类别。详见 [数据说明](../data/README.md) 和 [训练说明](../WINDOWS_TRAINING.md)。

Run `python tools/download_quickdraw.py --bitmaps` to download Quick, Draw! bitmaps for cards and relics and generate scribbles locally. See the [data guide](../data/README.md) and [training guide](../WINDOWS_TRAINING.md).
