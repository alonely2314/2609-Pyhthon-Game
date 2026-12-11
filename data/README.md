# 数据

- `quickdraw/simplified/*.ndjson`：Quick, Draw! 笔画子集（每类约 4000~7000 幅），游戏必需。
  用于卡面插画、怪物形象、画法示范，以及占位识别器的模板。
- `quickdraw/numpy_bitmap/*.npy`：卡牌 + 遗物类别的完整 28×28 位图，用来训练你的模型（游戏不读）。
- `cache/`：自动生成的缓存（识别模板、参考画、背景、卡面），删掉会在下次启动时重建。

重新下载：`python tools/download_quickdraw.py [--bitmaps]`
数据集许可：CC BY 4.0，https://github.com/googlecreativelab/quickdraw-dataset
