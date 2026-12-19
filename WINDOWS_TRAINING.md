# 从 Windows 启动 GPU 训练 · GPU training from Windows

## 已配置 WSL2 的电脑 · Training with an existing WSL2 setup

如果 Ubuntu-24.04 里已有 `~/tf-gpu` 训练环境，可在项目根目录的 PowerShell 里直接运行以下命令。即使提示符显示 `(.venv)`，启动脚本也会使用 WSL 中的 Python。

If Ubuntu-24.04 already has a training environment at `~/tf-gpu`, run these commands in PowerShell from the project root. The launcher uses Python inside WSL even when the prompt shows `(.venv)`.

```powershell
# Validate the data without starting training.
.\train_wsl.bat --check-data

# Run one trial epoch.
.\train_wsl.bat --quick

# Train for up to 30 epochs.
.\train_wsl.bat
```

`train_wsl.bat` 指定 Ubuntu-24.04 和 `~/tf-gpu/bin/python`，调用 `tools/train_windows.py --device gpu`。它不会安装依赖或改动 Windows 的游戏环境。传递路径时请使用项目相对路径（如 `training_runs/日期-时间`）或 Linux 路径。

`train_wsl.bat` runs `tools/train_windows.py --device gpu` using Ubuntu-24.04 and `~/tf-gpu/bin/python`. It leaves dependencies and the Windows game environment untouched. Pass project-relative paths such as `training_runs/20261212-160000` or Linux paths.

如果用游戏的 `.venv` 直接执行训练脚本，可能会提示缺少 TensorFlow。切换到训练入口即可。新训练会创建独立的运行目录，只有已完成至少一轮并保存了检查点的目录才可续训。

If the game’s `.venv` reports that TensorFlow is missing, use the training launcher. Each new run gets its own directory. To resume, choose a run with at least one completed epoch and a saved checkpoint.

## Windows 原生 GPU 训练（TensorFlow 2.10） · Native Windows GPU training (TensorFlow 2.10)

本训练包使用 **Python 3.10（64 位）+ TensorFlow 2.10.1 + Keras 2.10.0 + CUDA 11.2 + cuDNN 8.1**，在 Windows 直接训练 NVIDIA GPU，无需 WSL2。

For NVIDIA GPU training directly on Windows without WSL2, the kit uses **64-bit Python 3.10, TensorFlow 2.10.1, Keras 2.10.0, CUDA 11.2 and cuDNN 8.1**.

正式训练入口为 `tools/train_windows.py`。完整检查点包含优化器状态，Keras 3 使用 `.keras`，Keras 2 使用 `.h5`。游戏仍读取 NumPy 权重。原来的 `tools/train_model.py` 继续保留。

Use `tools/train_windows.py` for full training. Checkpoints include optimizer state and use `.keras` with Keras 3 or `.h5` with Keras 2. The game reads NumPy weights. The original `tools/train_model.py` is also available.

## 1. 准备 Windows 环境 · Prepare Windows

1. 安装适合所用显卡的 NVIDIA Windows 驱动，运行 `nvidia-smi` 确认驱动可用。<br>
   Install the NVIDIA Windows driver for your GPU and verify it with `nvidia-smi`.
2. 安装 Windows x86-64 版本的 Miniconda 或 Anaconda。<br>
   Install Miniconda or Anaconda for Windows x86-64.
3. 按 TensorFlow 安装文档安装所需的 Microsoft Visual C++ x64 运行库（如果电脑尚未安装）。<br>
   Install the Microsoft Visual C++ x64 runtime specified in the TensorFlow installation guide if needed.
4. 将整个项目复制到 Windows，例如 `D:\DoodleQuest\Python_Game_Update`。也可解压随附的 `Windows_Training_Kit.zip`，其中只有训练所需源码、说明和启动文件。<br>
   Copy the entire project to Windows, for example to `D:\DoodleQuest\Python_Game_Update`. Alternatively, extract the supplied `Windows_Training_Kit.zip`, which contains only the training source files, documentation and launchers.
5. 单独复制 `data/quickdraw/numpy_bitmap/*.npy`。训练包和 Git 仓库不包含这些大文件；Mac 的 `.venv` 不能在 Windows 使用。<br>
   Copy `data/quickdraw/numpy_bitmap/*.npy` separately. The kit and Git repository omit these large files. A macOS `.venv` cannot run on Windows.

官方安装依据：https://www.tensorflow.org/install/pip#windows-native

See the [official TensorFlow installation guide for native Windows](https://www.tensorflow.org/install/pip#windows-native).

这是旧版 CUDA 训练环境，能否使用 GPU 还取决于具体显卡。新型号若不受 CUDA 11.2/cuDNN 8.1 支持，不能保证只安装 TensorFlow 2.10 就能正常训练；应先运行下面的 GPU 检测和冒烟测试。`nvidia-smi` 显示的 CUDA Version 是驱动能力，并不表示当前训练环境已安装对应 CUDA Toolkit。

This setup uses an older CUDA release. Newer GPUs may lack support for CUDA 11.2 or cuDNN 8.1 even with TensorFlow 2.10 installed. Run the GPU check and smoke test below first. The CUDA version in `nvidia-smi` indicates driver capabilities. Check the training environment separately for the installed CUDA Toolkit version.

## 2. 安装训练环境 · Install the training environment

打开 **Miniconda Prompt / Anaconda Prompt**，进入项目目录：

Open **Miniconda Prompt or Anaconda Prompt**, switch to the project directory and run the setup script.

```bat
cd /d D:\DoodleQuest\Python_Game_Update
setup_training_windows.bat
```

脚本创建项目独立环境 `.conda-tf210`，通过 conda 安装 Python 3.10、CUDA 11.2 和 cuDNN 8.1，通过 pip 安装 `requirements-training.txt`，最后检查 TensorFlow 是否识别 GPU。检测不到 GPU 会报告失败。

The script creates a project environment at `.conda-tf210`, installs Python 3.10, CUDA 11.2 and cuDNN 8.1 with conda, then installs `requirements-training.txt` with pip. The final check fails if TensorFlow cannot detect a GPU.

此脚本不修改系统驱动，也不删除旧的 Python 环境。已有的 `.venv-train` 可以保留，但本训练包不再使用它。不要把新版 TensorFlow 或 Keras 3 安装进 `.conda-tf210`。

The script preserves your system driver and existing Python environments. You can keep `.venv-train`, although this kit no longer uses it. Keep newer TensorFlow releases and Keras 3 out of `.conda-tf210`.

对应的手动安装命令为：

For manual installation, run the equivalent commands below.

```bat
conda create --prefix .conda-tf210 -c conda-forge python=3.10 cudatoolkit=11.2 cudnn=8.1.0 pip -y
conda activate .\.conda-tf210
python -m pip install -r requirements-training.txt
python -c "import tensorflow as tf; print(tf.__version__); print(tf.config.list_physical_devices('GPU'))"
```

输出应包含 `2.10.1` 和非空 GPU 列表。这里使用 `tensorflow` 包，不额外安装 `tensorflow-gpu`。

Expect `2.10.1` and a nonempty GPU list. Install only `tensorflow` and skip the separate `tensorflow-gpu` package.

## 3. 数据检查、冒烟测试与正式训练 · Check data, run a smoke test and train

仍在同一 Miniconda/Anaconda Prompt，项目根目录执行：

Run these commands from the project root in the same Miniconda or Anaconda Prompt.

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

The launcher defaults to `--device gpu` and stops if it cannot detect a GPU. Pass `--device cpu` for a CPU test. The default batch size is 256 and the learning rate is 0.002. Training stops early after 8 consecutive epochs without improvement in validation accuracy.

默认关闭混合精度。显卡支持且测试通过后，可在新一轮训练时使用 `--mixed-precision on`；不保证每个 GPU 都能加速。显存不足时，从新运行目录使用 `--batch 128 --eval-batch 128` 重试。

Mixed precision is off by default. If your GPU supports it and passes testing, try `--mixed-precision on` for a new run. Speedups vary by GPU. If you run out of GPU memory, retry in a fresh run directory with `--batch 128 --eval-batch 128`.

如果缺少位图，激活环境后只下载训练需要的类别：

If bitmaps are missing, activate the environment and download just the required classes.

```bat
conda activate .\.conda-tf210
python -c "from game.recognition import ALL_CATEGORIES; from tools.download_quickdraw import download_bitmap; [download_bitmap(c) for c in ALL_CATEGORIES]"
```

卡牌和遗物类别自动从游戏配置读取，需要对应的完整 `.npy` 位图。额外的第 22 类 `scribble` 用来识别随机涂鸦。默认使用 11,000 张真人曲线和 33,000 张合成乱画，按 40,000 / 2,000 / 2,000 划分。来源和生成方法见 [data/README.md](data/README.md)。

Training reads card and relic classes from the game configuration and requires a complete `.npy` bitmap file for each. The 22nd class, `scribble`, detects random marks. By default, 11,000 human curves and 33,000 synthetic scribbles supply 40,000 training, 2,000 validation and 2,000 test images. See the [data guide](data/README.md) for sources and generation details.

训练目录已有 `scribble.npy` 时直接读取。缺少或数量不足时，训练脚本用仓库中的 `squiggle.ndjson` 和固定种子在内存中生成所需数量，不需要联网。运行 `python tools/download_quickdraw.py --bitmaps --only scribble` 可以预先保存默认的 44,000 张位图。续训时不要切换数据源或更改数量，脚本会校验涂鸦位图的 SHA-256。

Training reads `scribble.npy` when available. If the file is missing or too small, the script generates the required images offline in memory using the repository’s `squiggle.ndjson` and a fixed seed. Run `python tools/download_quickdraw.py --bitmaps --only scribble` to save the default 44,000 bitmaps in advance. Keep the source and sample count identical when resuming. The script verifies the SHA-256 digest of the scribble bitmaps.

新训练采用第 3 版划分方式，按 28×28 像素内容在所有类别和数据子集间去重。遇到重复图像时，脚本按固定种子从该类别剩余样本中补齐。可用的不同图像不足时请降低每类样本数。

New runs use version 3 of the splitting algorithm. It removes duplicate 28×28 pixel patterns across all classes and splits. A fixed seed selects replacements from the remaining samples in the same class. Reduce the per-class count if there are too few distinct images.

续训会沿用原来的划分方式和类别，并与 `split_indices.npz` 逐项核对。加上 `--check-data` 可以只检查数据和索引。旧的 21 类检查点仍按 21 类处理。要启用第 22 类随机涂鸦或改用去重后的划分，请开启独立训练。

Resuming preserves the original split method and classes and checks each index against `split_indices.npz`. Add `--check-data` to check only the data and indices. Older 21-class checkpoints retain 21 classes. Start a new run to add the 22nd class or use deduplicated splits.

## 4. 进度和断点续训 · Track progress and resume training

每次新训练创建独立 `training_runs/日期-时间/`：

Each new run creates a separate directory under `training_runs/` named by date and time.

| 文件 / File | 内容 / Contents |
|---|---|
| `training.log` | Python 输出、错误和每轮摘要；原生库日志可能只显示在终端 / Python output, errors and epoch summaries. Native library logs may appear only in the terminal. |
| `progress.json` | 当前轮、已完成轮、批次、评估/导出状态 / Current epoch, completed epochs, batch and evaluation or export status |
| `history.csv` | 每轮训练/验证 loss 和 accuracy / Training and validation loss and accuracy per epoch |
| `run_config.json` | 训练参数、类别、框架版本和网络配置 / Training parameters, classes, framework versions and network configuration |
| `split_indices.npz` | 训练、验证、测试样本索引 / Training, validation and test indices |
| `state.json` | 最近检查点、最佳轮、早停计数和训练历史 / Latest checkpoint, best epoch, early stopping counter and training history |
| `checkpoints/epoch-XXXX.keras` 或 / or `.h5` | 每轮完整模型，包含优化器状态 / Full model and optimizer state for each epoch |
| `tensorboard/` | TensorBoard 日志 / TensorBoard logs |
| `export/` | 最佳模型、游戏权重和测试报告 / Best model, game weights and test report |

`progress.json` 是最近一次更新的快照。异常退出时可能保留旧状态，需要结合更新时间及终端错误判断是否仍在运行。

`progress.json` captures the latest update and may be stale after a crash. Check its timestamp and terminal errors to see whether training is still running.

中断后从最近完整保存的一轮恢复，当前未保存的一轮会重跑。把示例目录换成实际输出的目录：

After an interruption, resume from the last fully saved epoch. Training repeats any unsaved epoch. Replace the sample paths with your actual run directory.

```bat
rem Resume a run that used the defaults.
train_windows.bat --resume "training_runs\20261212-160000"

rem Resume the five-epoch trial with its original settings.
train_windows.bat --per-class 6000 --val 1000 --test 1000 --epochs 5 --resume "training_runs\20261212-161000"
```

恢复时必须保持相同数据、类别、抽样参数、batch、总轮数、学习率、混合精度和框架版本；配置或样本划分不同会报错。数据内容没有做全文件哈希，不得用同名但不同内容的文件替换。恢复模型、优化器和早停计数，但不承诺随机增强、Dropout 或 GPU 计算逐位一致。同一目录只能运行一个训练进程。

Keep the data, classes, sampling parameters, batch size, total epochs, learning rate, mixed precision and framework versions identical. Configuration or split mismatches cause an error. The script does not hash every data file in full, so avoid replacing a file with different contents under the same name. Resuming restores the model, optimizer and early stopping counter. Random augmentation, dropout and GPU computations can produce bitwise differences. Run only one training process per directory.

首轮未完成时没有检查点，应开始一次新训练。目标轮数已完成或已经早停时，续训命令会直接评估和导出。对于本入口在 Keras 3 下保存的旧 `.h5` 检查点，续训时会重建 Adam 并读取原有优化器变量。缺少状态或变量不匹配时会停止，避免重置学习率进度。成功续训后的新检查点使用 `.keras`。

Start a new run if the first epoch ended before a checkpoint was saved. If training reached the target epoch or stopped early, resuming goes straight to evaluation and export. For older `.h5` checkpoints saved by this script under Keras 3, the script rebuilds Adam and loads the saved optimizer variables. Missing or mismatched state stops the run to preserve learning rate progress. After a successful resume, new checkpoints use `.keras`.

## 5. 导出到游戏 · Export to the game

成功训练后，`export/` 中包含：

After successful training, look in `export/` for the following files.

- `doodle_cnn.npz`：游戏读取的 NumPy 权重。<br>
  `doodle_cnn.npz` contains the NumPy weights the game loads.
- `doodle_cnn.h5`：最佳验证轮的 float32 部署副本；继续训练使用 `checkpoints/`，部署副本不带优化器。<br>
  `doodle_cnn.h5` is a float32 deployment copy of the best validation epoch. It omits the optimizer. Use `checkpoints/` to resume training.
- `train_report.json`：整体及各类别测试准确率、混淆矩阵、训练曲线、Keras 与 NumPy 校验。<br>
  `train_report.json` records overall and per-class test accuracy, the confusion matrix, training curves and Keras–NumPy verification results.

最佳轮选择和相似度校准使用验证集，测试集仅用于最终评估。导出校验关闭 TF32 并使用 float32，再按类别抽取测试样本对比 Keras 和 NumPy 输出。检查有限值、数值接近程度和预测一致率，通过后才生成最终 `doodle_cnn.npz`。失败时保留 `candidate.npz` 和报告。

The validation set determines the best epoch and similarity calibration. The test set is reserved for final evaluation. Export verification disables TF32, uses float32 and compares Keras and NumPy outputs on test samples from each class. The script writes the final `doodle_cnn.npz` only after checking for finite values, numerical agreement and prediction agreement. If verification fails, it keeps `candidate.npz` and the report.

报告中的 `per_class.scribble` 是随机涂鸦召回率，`scribble_false_rejection_rate` 是正常图案被误判成涂鸦的比例。两项都在全部类别上计算。`in_game_acc` 只统计角色卡牌样本，若被判成涂鸦也算错误。

In the report, `per_class.scribble` measures scribble recall and `scribble_false_rejection_rate` measures the fraction of normal drawings classified as scribbles. Both use the full set of classes. `in_game_acc` covers only character card samples and counts scribble predictions as errors.

先备份游戏原有权重，再把 `export/doodle_cnn.npz` 复制到游戏的 `models/weights/doodle_cnn.npz`。保持 `RECOGNIZER = "auto"` 并重启游戏。训练入口不会自动覆盖正在使用的游戏权重。

Back up the game’s existing weights, then copy `export/doodle_cnn.npz` to `models/weights/doodle_cnn.npz`. Keep `RECOGNIZER = "auto"` and restart the game. The training script leaves the active game weights in place until you replace them manually.

## 参考来源和实现说明 · References and implementation notes

本项目复用仓库已有 CNN 和权重格式，按游戏需求实现抽样、恢复、评估及导出检查；以下为使用的接口和配置依据。

The project reuses the existing CNN and weight format. Sampling, checkpoint recovery, evaluation and export checks are tailored to the game. The following references document the APIs and configuration.

- TensorFlow Windows GPU 安装 · TensorFlow GPU installation on Windows · https://www.tensorflow.org/install/pip#windows-native
- TensorFlow 2.10 构建依赖 · TensorFlow 2.10 build dependencies · https://www.tensorflow.org/install/source_windows
- Keras 2 Sequence · https://www.tensorflow.org/versions/r2.10/api_docs/python/tf/keras/utils/Sequence
- Keras 模型保存 · Saving Keras models · https://www.tensorflow.org/versions/r2.10/api_docs/python/tf/keras/models/save_model
- Quick, Draw! 数据集（CC BY 4.0） · Quick, Draw! dataset (CC BY 4.0) · https://github.com/googlecreativelab/quickdraw-dataset
