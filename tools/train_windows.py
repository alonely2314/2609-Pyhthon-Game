"""Train the game's CNN with TensorFlow on native Windows or WSL2.

API references (project-specific orchestration, not a copied training example):
https://www.tensorflow.org/install/pip
https://www.tensorflow.org/install/source_windows#gpu
https://www.tensorflow.org/versions/r2.10/api_docs/python/tf/keras/utils/Sequence
https://www.tensorflow.org/versions/r2.10/api_docs/python/tf/keras/models/save_model
Dataset: https://github.com/googlecreativelab/quickdraw-dataset (CC BY 4.0).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import platform
import sys
import time
import traceback

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "models"))

import numpy as np

from config import settings
from game.recognition import ALL_CATEGORIES, QUICKDRAW_CATEGORIES, SCRIBBLE
from tools.train_model import BLOCKS, EMBED, build_model, export_npz, load_bitmaps, role_accuracy, sample_indices


def write_json(path, value):
    """Replace a complete JSON file atomically, including on Windows."""
    path = Path(path)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    os.replace(temp, path)


class Tee:
    def __init__(self, console, log):
        self.console, self.log = console, log

    def write(self, text):
        self.console.write(text)
        self.log.write(text)
        self.flush()
        return len(text)

    def flush(self):
        self.console.flush()
        if not self.log.closed:
            self.log.flush()

    def close(self):
        # TensorFlow's logging handler can close this wrapper at interpreter exit.
        # The console and log are owned by the caller.
        self.flush()

    def isatty(self):
        return False


class BitmapData:
    """Memory-map images; hold only sample indices and the current batches in RAM."""
    def __init__(self, directory, categories, train, val, test, seed, *, schema=3):
        if schema not in (2, 3):
            raise ValueError(f"Unsupported training schema: {schema}")
        self.schema = schema
        seen = set() if schema >= 3 else None
        self.categories = list(categories)
        self.arrays = []
        self.source_shapes = []
        parts = {k: [] for k in ("train", "val", "test")}
        rng = np.random.default_rng(seed)
        for label, category in enumerate(categories):
            required = train + val + test
            arr = load_bitmaps(directory, category, required)
            indices = sample_indices(arr, category, required, rng, seen)
            for key, rows in (("train", indices[:train]), ("val", indices[train:train + val]),
                              ("test", indices[train + val:])):
                parts[key].append(np.column_stack((np.full(len(rows), label, np.int32), rows)).astype(np.int32))
            self.arrays.append(arr)
            self.source_shapes.append(list(arr.shape))
            print(f"  {category:<14} available={len(arr):>7} train={train} val={val} test={test}", flush=True)
        self.splits = {key: np.concatenate(value) for key, value in parts.items()}

    def batch(self, samples):
        labels = samples[:, 0]
        x = np.empty((len(samples), 28, 28, 1), np.uint8)
        for label in np.unique(labels):
            mask = labels == label
            x[mask] = self.arrays[int(label)][samples[mask, 1]].reshape(-1, 28, 28, 1)
        return x, labels


def arguments(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data-dir", type=Path, default=settings.QD_BITMAPS)
    p.add_argument("--runs-dir", type=Path, default=ROOT / "training_runs")
    p.add_argument("--resume", type=Path, help="Existing run directory; use the same training options")
    p.add_argument("--per-class", type=int, default=40000)
    p.add_argument("--val", type=int, default=2000)
    p.add_argument("--test", type=int, default=2000)
    p.add_argument("--epochs", type=int, default=30, help="Total target epochs, including completed epochs")
    p.add_argument("--batch", type=int, default=256)
    p.add_argument("--eval-batch", type=int, default=256)
    p.add_argument("--lr", type=float, default=0.002)
    p.add_argument("--patience", type=int, default=8)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--device", choices=("auto", "cpu", "gpu"), default="auto")
    p.add_argument("--mixed-precision", choices=("auto", "on", "off"), default="off")
    p.add_argument("--quick", action="store_true", help="2000 train / 300 val / 300 test per class, 1 epoch")
    p.add_argument("--check-data", action="store_true", help="Validate data/splits only, without TensorFlow")
    a = p.parse_args(argv)
    if a.quick:
        a.per_class, a.val, a.test, a.epochs = 2000, 300, 300, 1
    for name in ("per_class", "val", "test", "epochs", "batch", "eval_batch", "patience"):
        if getattr(a, name) <= 0:
            p.error(f"--{name.replace('_', '-')} must be positive")
    if not math.isfinite(a.lr) or a.lr <= 0:
        p.error("--lr must be finite and positive")
    if a.seed < 0:
        p.error("--seed must be nonnegative")
    return a


def training_config(a, data):
    config = dict(schema=data.schema, categories=data.categories, source_shapes=data.source_shapes,
                architecture={"conv_blocks": [list(block) for block in BLOCKS], "embedding": EMBED},
                **{key: getattr(a, key) for key in ("per_class", "val", "test", "seed", "batch",
                                                   "epochs", "lr", "patience", "mixed_precision")})
    if SCRIBBLE in data.categories:
        config["scribble_sha256"] = hashlib.sha256(data.arrays[data.categories.index(SCRIBBLE)]).hexdigest()
    return config


def validate_resume(old, current):
    changed = [key for key in current if old.get(key) != current[key]]
    if changed:
        raise ValueError("Resume configuration changed: " + ", ".join(changed)
                         + ". Restore the original options or start a new run.")


def prepare_data(a):
    schema = 3
    categories = ALL_CATEGORIES
    if a.resume:
        config = json.loads((a.resume / "run_config.json").read_text(encoding="utf-8"))
        schema = config["schema"]
        if schema == 2 and config["categories"] == QUICKDRAW_CATEGORIES:
            categories = QUICKDRAW_CATEGORIES  # Preserve pre-scribble output dimensions and labels.
    data = BitmapData(a.data_dir, categories, a.per_class, a.val, a.test, a.seed, schema=schema)
    if a.resume:
        validate_resume(config, training_config(a, data))
        with np.load(a.resume / "split_indices.npz", allow_pickle=False) as saved:
            for key, rows in data.splits.items():
                if not np.array_equal(rows, saved[key]):
                    raise ValueError("Dataset split changed; do not resume on different data/sampling code.")
    return data


def compile_model(keras, model, a, steps):
    optimizer = keras.optimizers.Adam(keras.optimizers.schedules.CosineDecay(a.lr, steps, alpha=0.02))
    model.compile(optimizer=optimizer,
                  loss=keras.losses.CategoricalCrossentropy(from_logits=True, label_smoothing=0.05),
                  metrics=["accuracy"])


def restore_legacy_optimizer(model, path):
    """Keras 3's legacy HDF5 loader builds Adam against an empty variable list."""
    import h5py
    opt = model.optimizer
    opt.build(model.trainable_variables)
    with h5py.File(path, "r") as source:
        group = source.get("optimizer_weights")
        if group is None or list(group.attrs.get("weight_names", ())) != [v.path for v in opt.variables]:
            raise ValueError(f"Cannot restore optimizer from {path}. Use the original training environment "
                             "or start a new run. Optimizer state will not be reset.")
        opt.set_weights([group[v.path][()] for v in opt.variables])


def save_checkpoint(model, run, epoch, modern):
    suffix = ".keras" if modern else ".h5"
    checkpoint = f"checkpoints/epoch-{epoch:04d}{suffix}"
    temp = run / "checkpoints" / f".epoch-{epoch:04d}.tmp{suffix}"
    model.save(str(temp))
    os.replace(temp, run / checkpoint)
    return checkpoint


def evaluate_and_export(keras, run, data, state, batch_size):
    # Train in optional mixed precision, but evaluate/export a float32 deployment copy.
    # This ensures the reference model uses the same arithmetic as NumPy inference.
    best = keras.models.load_model(run / state["best_checkpoint"], compile=False)
    keras.mixed_precision.set_global_policy("float32")
    model, embed = build_model(keras, len(data.categories), False)
    model.set_weights(best.get_weights())
    del best

    def predict_split(net, split):
        samples = data.splits[split]
        outputs = []
        for start in range(0, len(samples), batch_size):
            x, _ = data.batch(samples[start:start + batch_size])
            outputs.append(np.asarray(net(x, training=False), dtype=np.float32))
        return np.concatenate(outputs)

    logits = predict_split(model, "test")
    y = data.splits["test"][:, 0]
    pred = logits.argmax(1)
    count = len(data.categories)
    matrix = np.zeros((count, count), dtype=np.int64)
    np.add.at(matrix, (y, pred), 1)
    per_class = {cat: float((pred[y == i] == i).mean()) for i, cat in enumerate(data.categories)}
    in_game = role_accuracy(data.categories, logits, y)

    features = predict_split(embed, "val")
    features /= np.maximum(np.linalg.norm(features, axis=1, keepdims=True), 1e-9)
    labels = data.splits["val"][:, 0]
    centers = np.stack([features[labels == i].mean(0) for i in range(count)])
    centers /= np.maximum(np.linalg.norm(centers, axis=1, keepdims=True), 1e-9)
    cos = features @ centers.T
    lo = np.array([np.median(cos[labels != i, i]) for i in range(count)])
    hi = np.array([np.percentile(cos[labels == i, i], 85) for i in range(count)])
    meta = dict(test_acc=float((pred == y).mean()), in_game_acc=in_game, categories=count,
                per_class_train=len(data.splits["train"]) // count, epochs_run=state["completed_epochs"],
                best_epoch=state["best_epoch"], tf=state["tensorflow"], trained=time.strftime("%Y-%m-%d %H:%M"))
    export_dir = run / "export"
    export_dir.mkdir(exist_ok=True)
    candidate = export_dir / "candidate.npz"
    export_npz(model, data.categories, centers, lo, hi, meta, candidate)

    from numpy_cnn import NumpyCNN
    net = NumpyCNN(candidate)
    indices = np.concatenate([np.flatnonzero(y == i)[:3] for i in range(count)])
    outputs = []
    for start in range(0, len(indices), 8):
        x, _ = data.batch(data.splits["test"][indices[start:start + 8]])
        outputs.append(net.forward(x[..., 0].astype(np.float32) / 255.0)[0])
    actual = np.concatenate(outputs)
    expected = logits[indices]
    finite = bool(np.isfinite(actual).all() and np.isfinite(expected).all())
    diff = float(np.max(np.abs(actual - expected))) if finite else None
    agree = float((actual.argmax(1) == expected.argmax(1)).mean()) if finite else 0.0
    verified = finite and np.allclose(actual, expected, atol=2e-3, rtol=2e-3) and agree >= 0.99
    report = dict(meta, category_names=data.categories, per_class=per_class, confusion_matrix=matrix.tolist(),
                  numpy_max_diff=diff, numpy_agree=agree, export_verified=bool(verified),
                  history=state["history"], validation_note="Calibration uses validation data; test data only evaluates.")
    if SCRIBBLE in data.categories:
        sid = data.categories.index(SCRIBBLE)
        report["scribble_false_rejection_rate"] = float((pred[y != sid] == sid).mean())
    write_json(export_dir / "train_report.json", report)
    if not verified:
        raise RuntimeError(f"NumPy export check failed: diff={diff}, agreement={agree}. See {export_dir}; candidate not published.")
    model.save(str(export_dir / "doodle_cnn.h5"), save_format="h5", include_optimizer=False)
    os.replace(candidate, export_dir / "doodle_cnn.npz")
    print(f"\nTest accuracy: {meta['test_acc']:.4f}; role-restricted accuracy: {in_game}")
    print(f"NumPy check: max difference={diff:.3g}, prediction agreement={agree:.4f}")
    print(f"Verified export: {export_dir / 'doodle_cnn.npz'}")
    return meta


def train(a, run, data):
    import tensorflow as tf
    keras = tf.keras
    tf_version = tuple(int(part) for part in tf.__version__.split(".")[:2])
    if tf_version < (2, 10):
        raise ValueError("This entry point requires TensorFlow 2.10 or newer.")
    if a.device == "cpu":
        tf.config.set_visible_devices([], "GPU")
    gpus = tf.config.get_visible_devices("GPU")
    if a.device == "gpu" and not gpus:
        raise ValueError("No TensorFlow GPU detected. Check NVIDIA driver, CUDA 11.2 and cuDNN 8.1 in the activated conda environment."
                         " See WINDOWS_TRAINING.md; use --device cpu only for an intentional CPU test.")
    for gpu in gpus:
        tf.config.experimental.set_memory_growth(gpu, True)
    mixed = a.mixed_precision == "on" or (a.mixed_precision == "auto" and bool(gpus))
    if mixed and not gpus:
        raise ValueError("Mixed precision requested without GPU; use --mixed-precision off.")
    keras.mixed_precision.set_global_policy("mixed_float16" if mixed else "float32")
    keras.utils.set_random_seed(a.seed)
    print(f"TensorFlow {tf.__version__}; GPU={gpus}; precision={'mixed_float16' if mixed else 'float32'}")
    cfg = training_config(a, data)
    import keras as keras_package
    modern = int(keras_package.__version__.split(".")[0]) >= 3
    steps = math.ceil(len(data.splits["train"]) / a.batch) * a.epochs
    cfg.update(tensorflow=tf.__version__, keras=keras_package.__version__, effective_mixed=mixed)
    state_path = run / "state.json"
    if a.resume:
        validate_resume(json.loads((run / "run_config.json").read_text(encoding="utf-8")), cfg)
        if not state_path.exists():
            raise ValueError("No completed epoch checkpoint. Start a new run without --resume.")
        state = json.loads(state_path.read_text(encoding="utf-8"))
    else:
        write_json(run / "run_config.json", cfg)
        np.savez_compressed(run / "split_indices.npz", **data.splits)
        state = dict(completed_epochs=0, best_val_accuracy=-1.0, best_epoch=0, wait=0,
                     history=[], tensorflow=tf.__version__)

    # TF 2.10 uses Sequence. Configure workers on fit(), not the constructor.
    # https://www.tensorflow.org/versions/r2.10/api_docs/python/tf/keras/utils/Sequence
    class Batches(keras.utils.Sequence):
        def __init__(self, split, batch, shuffle=False, epoch=0):
            super().__init__()
            self.samples, self.batch_size = data.splits[split], batch
            self.shuffle, self.epoch = shuffle, epoch
            self.order = np.arange(len(self.samples))
            self.reorder()

        def reorder(self):
            if self.shuffle:
                self.order = np.random.default_rng(a.seed + self.epoch).permutation(len(self.samples))

        def __len__(self):
            return math.ceil(len(self.samples) / self.batch_size)

        def __getitem__(self, index):
            x, y = data.batch(self.samples[self.order[index * self.batch_size:(index + 1) * self.batch_size]])
            return x, np.eye(len(data.categories), dtype=np.float32)[y]

        def on_epoch_end(self):
            self.epoch += 1
            self.reorder()

    class SaveEpoch(keras.callbacks.Callback):
        def on_epoch_begin(self, epoch, logs=None):
            self.epoch = epoch

        def on_train_batch_end(self, batch, logs=None):
            if batch % 100 == 0:
                write_json(run / "progress.json", dict(status="training", current_epoch=self.epoch + 1,
                           completed_epochs=state["completed_epochs"], target_epochs=a.epochs,
                           batch=batch + 1, batches_per_epoch=len(train_batches), updated=time.strftime("%Y-%m-%d %H:%M:%S")))

        def on_epoch_end(self, epoch, logs=None):
            metrics = {key: float(value) for key, value in (logs or {}).items()}
            if not all(math.isfinite(value) for value in metrics.values()):
                raise RuntimeError("Non-finite training metrics; previous epoch checkpoint is preserved.")
            improved = metrics["val_accuracy"] > state["best_val_accuracy"]
            checkpoint = save_checkpoint(self.model, run, epoch + 1, modern)
            state.update(completed_epochs=epoch + 1, last_checkpoint=checkpoint,
                         wait=0 if improved else state["wait"] + 1)
            if improved:
                state.update(best_val_accuracy=metrics["val_accuracy"], best_epoch=epoch + 1, best_checkpoint=checkpoint)
            state["history"].append(dict(epoch=epoch + 1, **metrics))
            write_json(state_path, state)
            with (run / "history.csv").open("w", newline="", encoding="utf-8") as stream:
                writer = csv.DictWriter(stream, fieldnames=list(state["history"][0]))
                writer.writeheader()
                writer.writerows(state["history"])
            write_json(run / "progress.json", dict(status="epoch_completed", completed_epochs=epoch + 1,
                       target_epochs=a.epochs, best_epoch=state["best_epoch"], **metrics))
            print(f"Saved epoch {epoch + 1}/{a.epochs}; best epoch={state['best_epoch']}; val_accuracy={metrics['val_accuracy']:.4f}")
            if state["wait"] >= a.patience:
                print(f"Early stopping: validation accuracy has not improved for {a.patience} epochs.")
                self.model.stop_training = True

    if state["completed_epochs"] < a.epochs and state["wait"] < a.patience:
        if a.resume:
            path = run / state["last_checkpoint"]
            if modern and path.suffix == ".h5":
                model = keras.models.load_model(path, compile=False)
                compile_model(keras, model, a, steps)
                restore_legacy_optimizer(model, path)
            else:
                model = keras.models.load_model(path)
            if not getattr(model, "optimizer", None) or int(model.optimizer.iterations.numpy()) == 0:
                raise ValueError(f"Missing optimizer state in {path}; refusing to restart the schedule.")
        else:
            model, _ = build_model(keras, len(data.categories), mixed)
            compile_model(keras, model, a, steps)
        model.summary()
        train_batches = Batches("train", a.batch, True, state["completed_epochs"])
        fit_options = {}
        # Keras 3 removed the Sequence worker arguments; older tf.keras still accepts them.
        if not modern:
            fit_options.update(workers=1, use_multiprocessing=False, max_queue_size=2)
        model.fit(train_batches, validation_data=Batches("val", a.eval_batch), shuffle=False,
                  initial_epoch=state["completed_epochs"], epochs=a.epochs, verbose=2,
                  callbacks=[SaveEpoch(), keras.callbacks.TensorBoard(log_dir=str(run / "tensorboard"))],
                  **fit_options)
    write_json(run / "progress.json", dict(status="evaluating_and_exporting", completed_epochs=state["completed_epochs"]))
    # Compare NumPy with float32 operations, avoiding reduced-precision TF32 on NVIDIA GPUs.
    tf.config.experimental.enable_tensor_float_32_execution(False)
    meta = evaluate_and_export(keras, run, data, state, a.eval_batch)
    write_json(run / "progress.json", dict(status="complete", **meta))


def main(argv=None):
    a = arguments(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    if a.check_data:
        data = prepare_data(a)
        print("Data check passed:", {key: len(value) for key, value in data.splits.items()})
        return 0
    if importlib.util.find_spec("tensorflow") is None:
        print(f"TensorFlow is missing from {sys.executable} (Python {platform.python_version()}).",
              file=sys.stderr)
        if sys.platform == "win32":
            print(r"From the project folder, run .\train_wsl.bat for WSL2 (Ubuntu-24.04, ~/tf-gpu) "
                  r"or .\train_windows.bat for native Windows (.conda-tf210).", file=sys.stderr)
        else:
            print("Run this script with a TensorFlow environment. See WINDOWS_TRAINING.md.", file=sys.stderr)
        return 1
    run = a.resume.resolve() if a.resume else a.runs_dir.resolve() / time.strftime("%Y%m%d-%H%M%S")
    if a.resume and not (run / "run_config.json").exists():
        raise ValueError(f"Not a training run directory: {run}")
    run.mkdir(parents=True, exist_ok=bool(a.resume))
    (run / "checkpoints").mkdir(exist_ok=True)
    original_out, original_err = sys.stdout, sys.stderr
    with (run / "training.log").open("a", encoding="utf-8", buffering=1) as log:
        sys.stdout, sys.stderr = Tee(original_out, log), Tee(original_err, log)
        try:
            print(f"Run directory: {run}\nPython {platform.python_version()}; OS {platform.platform()}")
            data = prepare_data(a)
            train(a, run, data)
            return 0
        except KeyboardInterrupt:
            print("Interrupted. Resume from the last fully saved epoch using --resume and the same options.")
            return 130
        except Exception:
            traceback.print_exc()
            print(f"Training failed. Inspect {run / 'training.log'}. Completed checkpoints are preserved.")
            return 1
        finally:
            sys.stdout, sys.stderr = original_out, original_err


if __name__ == "__main__":
    sys.exit(main())
