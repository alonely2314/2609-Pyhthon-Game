# 数据

- `quickdraw/simplified/*.ndjson`：Quick, Draw! 笔画子集（每类约 4000~7000 幅），游戏必需。
  用于卡面插画、怪物形象、画法示范，以及占位识别器的模板。
- `quickdraw/numpy_bitmap/*.npy`：卡牌 + 遗物类别的完整 28×28 位图，用来训练你的模型（游戏不读）。
- `cache/`：自动生成的缓存（识别模板、参考画、背景、卡面），删掉会在下次启动时重建。

## 随机涂鸦

`scribble` 是本项目的拒识类别，不对应卡牌或遗物。原始笔画来自 Google [Quick, Draw!](https://github.com/googlecreativelab/quickdraw-dataset) 的 [squiggle](https://storage.googleapis.com/quickdraw_dataset/full/simplified/squiggle.ndjson) 子集，按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 使用。仓库保留前 5,000,000 字节中的完整记录。转换时只选 `recognized=true` 的曲线，不把其他类别中未识别的画当作乱画。

`game/recognition/scribbles.py` 每四张取一张真人曲线，另外三张用固定种子生成交叉折线、短划、来回乱划、绕圈和游走曲线。真人曲线用完后用合成图补齐。两者都走游戏的居中、缩放和抗锯齿流程，按最终位图去重，生成黑底白线的 `uint8 (N, 784)` 数组。默认 44,000 张与其他类别等量抽样，训练、验证和测试索引互斥。模板识别器直接用同一生成器构造样本。

- 生成默认位图文件可运行 `python tools/download_quickdraw.py --bitmaps --only scribble`。已有文件会跳过。
- 仅有原始笔画时也可直接训练，两个训练入口都会按需在内存中生成涂鸦位图。
- 运行 `python tools/train_windows.py --check-data` 检查全部类别和样本数。

重新下载：`python tools/download_quickdraw.py [--bitmaps]`
数据集许可：CC BY 4.0，https://github.com/googlecreativelab/quickdraw-dataset
