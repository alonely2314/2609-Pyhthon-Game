# 接入你的识别模型

游戏通过 `game/recognition/base.py` 里的 `Recognizer` 接口识别手绘图。
现在用的是占位识别器 `TemplateRecognizer`（Quick, Draw! 模板匹配，零训练）。
你的模型训练好之后，只需要改 `models/my_model.py`：

1. 权重放到 `models/weights/`
2. 在 `MyModelRecognizer.__init__` 里加载模型
3. 在 `predict()` 里返回 `RecognitionResult(ranking=[(类别, 概率), ...], similarity={类别: 0~1})`
4. `is_available()` 改成 `return WEIGHTS.exists()`

`config/settings.py` 里 `RECOGNIZER = "auto"` 时，`my_model.py` 可用就会自动切换过去。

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

`predict(drawing, candidates)` 的 `candidates` 是当前角色的 5~6 个类别，只在这里面选即可。

## 相似度 → 加成

`similarity` 决定“形似”一项（见 `game/drawing/quality.py`）：

| 相似度 | 评语 | 数值倍率 |
|---|---|---|
| ≥ 0.85 | 惟妙惟肖 | ×1.30 |
| ≥ 0.60 | 形神兼备 | ×1.15 |
| ≥ 0.35 | 略具其形 | ×1.00 |
| 其他 | 勉强能认 | ×0.85 |
| < 0.12 | 认不出来，不出牌、不消耗行动值 | |

如果你的模型只输出 softmax 概率，可以直接不填 `similarity`（会用概率代替），
或者参考 `template_knn.py` 的做法：用留出样本把原始分数校准到 0~1。

## 训练数据

`python tools/download_quickdraw.py --bitmaps` 下载 11 个卡牌类别的完整位图（约 1.3 GB），
已经下载到 `data/quickdraw/numpy_bitmap/`。
