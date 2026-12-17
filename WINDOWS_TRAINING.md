# 从 Windows 启动 GPU 训练

## 已配置 WSL2 的电脑

如果 Ubuntu-24.04 里已有 `~/tf-gpu` 训练环境，可在项目根目录的 PowerShell 里直接运行以下命令。即使提示符显示 `(.venv)`，启动脚本也会使用 WSL 中的 Python。

```powershell
# Validate the data without starting training.
.\train_wsl.bat --check-data

# Run one trial epoch.
.\train_wsl.bat --quick

# Train for up to 30 epochs.
.\train_wsl.bat
```

`train_wsl.bat` 指定 Ubuntu-24.04 和 `~/tf-gpu/bin/python`，调用 `tools/train_windows.py --device gpu`。它不会安装依赖或改动 Windows 的游戏环境。传递路径时请使用项目相对路径（如 `training_runs/日期-时间`）或 Linux 路径。

如果用游戏的 `.venv` 直接执行训练脚本，可能会提示缺少 TensorFlow。切换到训练入口即可。新训练会创建独立的运行目录，只有已完成至少一轮并保存了检查点的目录才可续训。

## Windows 原生 GPU 训练（TensorFlow 2.10）

本训练包使用 **Python 3.10（64 位）+ TensorFlow 2.10.1 + Keras 2.10.0 + CUDA 11.2 + cuDNN 8.1**，在 Windows 直接训练 NVIDIA GPU，无需 WSL2。

正式训练入口为 `tools/train_windows.py`。完整检查点包含优化器状态，Keras 3 使用 `.keras`，Keras 2 使用 `.h5`。游戏仍读取 NumPy 权重。原来的 `tools/train_model.py` 继续保留。

## 1. 准备 Windows 环境

1. 安装适合所用显卡的 NVIDIA Windows 驱动，运行 `nvidia-smi` 确认驱动可用。
2. 安装 Windows x86-64 版本的 Miniconda 或 Anaconda。
3. 按 TensorFlow 安装文档安装所需的 Microsoft Visual C++ x64 运行库（如果电脑尚未安装）。
4. 将整个项目复制到 Windows，例如 `D:\DoodleQuest\Python_Game_Update`。也可解压随附的 `Windows_Training_Kit.zip`，其中只有训练所需源码、说明和启动文件。
5. 单独复制 `data/quickdraw/numpy_bitmap/*.npy`。训练包和 Git 仓库不包含这些大文件；Mac 的 `.venv` 不能在 Windows 使用。

官方安装依据：https://www.tensorflow.org/install/pip#windows-native

这是旧版 CUDA 训练环境，能否使用 GPU 还取决于具体显卡。新型号若不受 CUDA 11.2/cuDNN 8.1 支持，不能保证只安装 TensorFlow 2.10 就能正常训练；应先运行下面的 GPU 检测和冒烟测试。`nvidia-smi` 显示的 CUDA Version 是驱动能力，并不表示当前训练环境已安装对应 CUDA Toolkit。

## 2. 安装训练环境

打开 **Miniconda Prompt / Anaconda Prompt**，进入项目目录：

```bat
cd /d D:\DoodleQuest\Python_Game_Update
setup_training_windows.bat
```

脚本创建项目独立环境 `.conda-tf210`，通过 conda 安装 Python 3.10、CUDA 11.2 和 cuDNN 8.1，通过 pip 安装 `requirements-training.txt`，最后检查 TensorFlow 是否识别 GPU。检测不到 GPU 会报告失败。

此脚本不修改系统驱动，也不删除旧的 Python 环境。已有的 `.venv-train` 可以保留，但本训练包不再使用它。不要把新版 TensorFlow 或 Keras 3 安装进 `.conda-tf210`。

对应的手动安装命令为：

```bat
conda create --prefix .conda-tf210 -c conda-forge python=3.10 cudatoolkit=11.2 cudnn=8.1.0 pip -y
conda activate .\.conda-tf210
python -m pip install -r requirements-training.txt
python -c "import tensorflow as tf; print(tf.__version__); print(tf.config.list_physical_devices('GPU'))"
```

输出应包含 `2.10.1` 和非空 GPU 列表。这里使用 `tensorflow` 包，不额外安装 `tensorflow-gpu`。

## 3. 数据检查、冒烟测试与正式训练

仍在同一 Miniconda/Anaconda Prompt，项目根目录执行：

```bat
rem Check all categories and splits without starting training.
train_windows.bat --check-data

rem One epoch with 2000 training, 300 validation and 300 test images per class.
train_windows.bat --quick

rem Five epochs with 6000 training images per class.
train_windows.bat --per-class 6000 --val 1000 --test 1000 --epochs 5

rem Up to 30 epochs with 40000 training, 2000 validation and 2000 test images per class.
train_windows.bat
```

启动脚本默认 `--device gpu`，检测不到 GPU 时停止，不会悄悄使用 CPU。若有意测试 CPU，可加 `--device cpu`。默认 batch=256、学习率=0.002、连续 8 轮验证准确率不提升提前停止。

默认关闭混合精度。显卡支持且测试通过后，可在新一轮训练时使用 `--mixed-precision on`；不保证每个 GPU 都能加速。显存不足时，从新运行目录使用 `--batch 128 --eval-batch 128` 重试。

如果缺少位图，激活环境后只下载训练需要的类别：

```bat
conda activate .\.conda-tf210
python -c "from game.recognition import ALL_CATEGORIES; from tools.download_quickdraw import download_bitmap; [download_bitmap(c) for c in ALL_CATEGORIES]"
```

卡牌和遗物类别自动从游戏配置读取，需要对应的完整 `.npy` 位图。额外的第 22 类 `scribble` 用来识别随机涂鸦。默认使用 11,000 张真人曲线和 33,000 张合成乱画，按 40,000 / 2,000 / 2,000 划分。来源和生成方法见 [data/README.md](data/README.md)。

训练目录已有 `scribble.npy` 时直接读取。缺少或数量不足时，训练脚本用仓库中的 `squiggle.ndjson` 和固定种子在内存中生成所需数量，不需要联网。运行 `python tools/download_quickdraw.py --bitmaps --only scribble` 可以预先保存默认的 44,000 张位图。续训时不要切换数据源或更改数量，脚本会校验涂鸦位图的 SHA-256。

新训练采用第 3 版划分方式，按 28×28 像素内容在所有类别和数据子集间去重。遇到重复图像时，脚本按固定种子从该类别剩余样本中补齐。可用的不同图像不足时请降低每类样本数。

续训会沿用原来的划分方式和类别，并与 `split_indices.npz` 逐项核对。加上 `--check-data` 可以只检查数据和索引。旧的 21 类检查点仍按 21 类处理。要启用第 22 类随机涂鸦或改用去重后的划分，请开启独立训练。

## 4. 进度和断点续训

每次新训练创建独立 `training_runs/日期-时间/`：

| 文件 | 内容 |
|---|---|
| `training.log` | Python 输出、错误和每轮摘要；原生库日志可能只显示在终端 |
| `progress.json` | 当前轮、已完成轮、批次、评估/导出状态 |
| `history.csv` | 每轮训练/验证 loss 和 accuracy |
| `run_config.json` | 训练参数、类别、框架版本和网络配置 |
| `split_indices.npz` | 训练、验证、测试样本索引 |
| `state.json` | 最近检查点、最佳轮、早停计数和训练历史 |
| `checkpoints/epoch-XXXX.keras` 或 `.h5` | 每轮完整模型，包含优化器状态 |
| `tensorboard/` | TensorBoard 日志 |
| `export/` | 最佳模型、游戏权重和测试报告 |

`progress.json` 是最近一次更新的快照。异常退出时可能保留旧状态，需要结合更新时间及终端错误判断是否仍在运行。

中断后从最近完整保存的一轮恢复，当前未保存的一轮会重跑。把示例目录换成实际输出的目录：

```bat
rem Resume a run that used the defaults.
train_windows.bat --resume "training_runs\20261212-160000"

rem Resume the five-epoch trial with its original settings.
train_windows.bat --per-class 6000 --val 1000 --test 1000 --epochs 5 --resume "training_runs\20261212-161000"
```

恢复时必须保持相同数据、类别、抽样参数、batch、总轮数、学习率、混合精度和框架版本；配置或样本划分不同会报错。数据内容没有做全文件哈希，不得用同名但不同内容的文件替换。恢复模型、优化器和早停计数，但不承诺随机增强、Dropout 或 GPU 计算逐位一致。同一目录只能运行一个训练进程。

首轮未完成时没有检查点，应开始一次新训练。目标轮数已完成或已经早停时，续训命令会直接评估和导出。对于本入口在 Keras 3 下保存的旧 `.h5` 检查点，续训时会重建 Adam 并读取原有优化器变量。缺少状态或变量不匹配时会停止，避免重置学习率进度。成功续训后的新检查点使用 `.keras`。

## 5. 导出到游戏

成功训练后，`export/` 中包含：

- `doodle_cnn.npz`：游戏读取的 NumPy 权重。
- `doodle_cnn.h5`：最佳验证轮的 float32 部署副本；继续训练使用 `checkpoints/`，部署副本不带优化器。
- `train_report.json`：整体及各类别测试准确率、混淆矩阵、训练曲线、Keras 与 NumPy 校验。

最佳轮选择和相似度校准使用验证集，测试集仅用于最终评估。导出校验关闭 TF32 并使用 float32，再按类别抽取测试样本对比 Keras 和 NumPy 输出。检查有限值、数值接近程度和预测一致率，通过后才生成最终 `doodle_cnn.npz`。失败时保留 `candidate.npz` 和报告。

报告中的 `per_class.scribble` 是随机涂鸦召回率，`scribble_false_rejection_rate` 是正常图案被误判成涂鸦的比例。两项都在全部类别上计算。`in_game_acc` 只统计角色卡牌样本，若被判成涂鸦也算错误。

先备份游戏原有权重，再把 `export/doodle_cnn.npz` 复制到游戏的 `models/weights/doodle_cnn.npz`。保持 `RECOGNIZER = "auto"` 并重启游戏。训练入口不会自动覆盖正在使用的游戏权重。

## 参考来源和实现说明

本项目复用仓库已有 CNN 和权重格式，按游戏需求实现抽样、恢复、评估及导出检查；以下为使用的接口和配置依据。

- TensorFlow Windows GPU 安装：https://www.tensorflow.org/install/pip#windows-native
- TensorFlow 2.10 构建依赖：https://www.tensorflow.org/install/source_windows
- Keras 2 Sequence：https://www.tensorflow.org/versions/r2.10/api_docs/python/tf/keras/utils/Sequence
- Keras 模型保存：https://www.tensorflow.org/versions/r2.10/api_docs/python/tf/keras/models/save_model
- Quick, Draw! 数据集（CC BY 4.0）：https://github.com/googlecreativelab/quickdraw-dataset
