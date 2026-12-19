# 数据 · Data

- `quickdraw/simplified/*.ndjson`：Quick, Draw! 笔画子集（每类约 4000~7000 幅），游戏必需。
  用于卡面插画、怪物形象、画法示范，以及备用识别器的模板。<br>
  The game requires the Quick, Draw! stroke files in `quickdraw/simplified/*.ndjson` (about 4,000–7,000 drawings per class) for card art, monsters, drawing demonstrations and fallback recognition templates.
- `quickdraw/numpy_bitmap/*.npy`：卡牌、遗物和涂鸦类别的 28×28 训练位图（游戏不读）。<br>
  `quickdraw/numpy_bitmap/*.npy` contains 28×28 training images for cards, relics and scribbles. These files are used only during training.
- `cache/`：自动生成的缓存（识别模板、参考画、背景、卡面），删掉会在下次启动时重建。<br>
  The game automatically rebuilds missing files in `cache/` on startup, including recognition templates, reference drawings, backgrounds and card art.

## 随机涂鸦 · Scribbles

`scribble` 是本项目的拒识类别，不对应卡牌或遗物。原始笔画来自 Google [Quick, Draw!](https://github.com/googlecreativelab/quickdraw-dataset) 的 [squiggle](https://storage.googleapis.com/quickdraw_dataset/full/simplified/squiggle.ndjson) 子集，按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 使用。仓库保留前 5,000,000 字节中的完整记录。转换时只选 `recognized=true` 的曲线，不把其他类别中未识别的画当作乱画。

The `scribble` class lets the recognizer reject stray marks. It has no associated card or relic. The strokes come from the [squiggle subset](https://storage.googleapis.com/quickdraw_dataset/full/simplified/squiggle.ndjson) of Google’s [Quick, Draw! dataset](https://github.com/googlecreativelab/quickdraw-dataset), licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The repository keeps complete records from the first 5,000,000 bytes. Conversion uses only curves marked `recognized=true` and excludes unrecognized drawings from other classes.

`game/recognition/scribbles.py` 每四张取一张真人曲线，另外三张用固定种子生成交叉折线、短划、来回乱划、绕圈和游走曲线。真人曲线用完后用合成图补齐。两者都走游戏的居中、缩放和抗锯齿流程，按最终位图去重，生成黑底白线的 `uint8 (N, 784)` 数组。默认 44,000 张与其他类别等量抽样，训练、验证和测试索引互斥。模板识别器直接用同一生成器构造样本。

For every four images, `game/recognition/scribbles.py` takes one human drawing and generates three examples with a fixed seed using crossing polylines, short strokes, back-and-forth marks, loops and random walks. Once human samples run out, the generator fills the remaining slots with synthetic images. Both sources use the game’s centering, scaling and antialiasing routines. The generator removes duplicate bitmaps and returns white lines on black as a `uint8` array of shape `(N, 784)`. The default 44,000 images match the sample count for each other class. Training, validation and test indices are disjoint. The template recognizer uses the same generator directly.

- 生成默认位图文件可运行 `python tools/download_quickdraw.py --bitmaps --only scribble`。已有文件会跳过。<br>
  Run `python tools/download_quickdraw.py --bitmaps --only scribble` to create the default bitmap file. The command skips existing files.
- 仅有原始笔画时也可直接训练，两个训练入口都会按需在内存中生成涂鸦位图。<br>
  With only the raw scribble strokes available, either training script can generate scribble bitmaps in memory as needed.
- 运行 `python tools/train_windows.py --check-data` 检查全部类别和样本数。<br>
  Run `python tools/train_windows.py --check-data` to check all classes and sample counts.

重新下载：`python tools/download_quickdraw.py [--bitmaps]`

Download the dataset again with `python tools/download_quickdraw.py [--bitmaps]`.
数据集许可：CC BY 4.0，https://github.com/googlecreativelab/quickdraw-dataset

The [Quick, Draw! dataset](https://github.com/googlecreativelab/quickdraw-dataset) uses CC BY 4.0.
