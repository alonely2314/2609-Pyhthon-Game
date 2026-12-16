"""Training data isolation and checkpoint configuration guards; no TensorFlow needed."""
import contextlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
from types import SimpleNamespace

import numpy as np

from config import settings
from tools.train_model import load_data
from tools.train_windows import (BitmapData, Tee, arguments, main, prepare_data, save_checkpoint, train,
                                 training_config, validate_resume, write_json)


class WindowsTrainingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.categories = ["sword", "cloud"]
        for label, category in enumerate(self.categories):
            images = np.zeros((30, 784), dtype=np.uint8)
            images[:, 0] = np.arange(30)
            images[:, 1] = label
            np.save(self.root / (category + ".npy"), images)

    def load(self, seed=42):
        with contextlib.redirect_stdout(io.StringIO()):
            return BitmapData(self.root, self.categories, 12, 5, 4, seed)

    def test_splits_are_exact_disjoint_and_reproducible(self):
        first, same, different = self.load(), self.load(), self.load(99)
        for key, count in (("train", 12), ("val", 5), ("test", 4)):
            self.assertEqual(len(first.splits[key]), 2 * count)
            np.testing.assert_array_equal(first.splits[key], same.splits[key])
        for label in range(2):
            sets = [set(rows[rows[:, 0] == label, 1]) for rows in first.splits.values()]
            self.assertFalse(sets[0] & sets[1] or sets[0] & sets[2] or sets[1] & sets[2])
        self.assertFalse(np.array_equal(first.splits["train"], different.splits["train"]))

    def test_batch_preserves_labels_and_pixel_values_across_classes(self):
        data = self.load()
        samples = data.splits["test"][[0, 4, 2, 5, 1]]
        x, labels = data.batch(samples)
        self.assertEqual(x.shape, (5, 28, 28, 1))
        self.assertEqual(x.dtype, np.uint8)
        np.testing.assert_array_equal(x[:, 0, 0, 0], samples[:, 1])
        np.testing.assert_array_equal(x[:, 0, 1, 0], labels)

    def test_both_loaders_resample_duplicate_pixels_across_classes_and_splits(self):
        rng = np.random.default_rng(42)
        first, second = [rng.choice(30, 21, replace=False) for _ in self.categories]
        sword, cloud = [np.load(self.root / f"{name}.npy") for name in self.categories]
        cloud[second[0]] = sword[first[0]]
        cloud[second[12]] = sword[first[17]]
        cloud[second[18]] = cloud[second[5]]
        np.save(self.root / "cloud.npy", cloud)
        data, repeat = self.load(), self.load()
        self.assertEqual(data.schema, 3)
        with patch.object(settings, "QD_BITMAPS", self.root), contextlib.redirect_stdout(io.StringIO()):
            direct = load_data(self.categories, 12, 5, 4, 42)
        seen = set()
        for key, rows in data.splits.items():
            pixels = list(map(bytes, data.batch(rows)[0]))
            self.assertCountEqual(pixels, map(bytes, direct[key][0]))
            self.assertFalse(seen.intersection(pixels))
            seen.update(pixels)
            np.testing.assert_array_equal(rows, repeat.splits[key])
        self.assertEqual(len(seen), 42)

    def test_not_enough_unique_pixels_fails(self):
        np.save(self.root / "cloud.npy", np.zeros((30, 784), np.uint8))
        with self.assertRaisesRegex(ValueError, "unique images"):
            self.load()

    def test_resume_preserves_old_indices_and_checks_saved_splits(self):
        a = arguments(["--resume", str(self.root), "--data-dir", str(self.root),
                       "--per-class", "12", "--val", "5", "--test", "4"])
        np.save(self.root / "cloud.npy", np.zeros((30, 784), np.uint8))
        with patch("tools.train_windows.QUICKDRAW_CATEGORIES", self.categories), \
                contextlib.redirect_stdout(io.StringIO()):
            legacy = BitmapData(self.root, self.categories, 12, 5, 4, 42, schema=2)
            write_json(self.root / "run_config.json", training_config(a, legacy))
            saved = self.root / "split_indices.npz"
            np.savez(saved, **legacy.splits)
            restored = prepare_data(a)
            np.testing.assert_array_equal(restored.splits["train"], legacy.splits["train"])
            legacy.splits["test"][0, 1] = -1
            np.savez(saved, **legacy.splits)
            with self.assertRaisesRegex(ValueError, "split changed"):
                prepare_data(a)

    def test_full_checkpoint_format_and_atomic_replace(self):
        (self.root / "checkpoints").mkdir()
        model = Mock()
        for modern, suffix in ((True, ".keras"), (False, ".h5")):
            def save(path):
                self.assertTrue(path.endswith(suffix))
                Path(path).write_bytes(b"complete")

            model.save.side_effect = save
            name = save_checkpoint(model, self.root, 2, modern)
            self.assertEqual(name, f"checkpoints/epoch-0002{suffix}")
            model.save.side_effect = OSError("interrupted")
            with self.assertRaises(OSError):
                save_checkpoint(model, self.root, 2, modern)
            self.assertEqual((self.root / name).read_bytes(), b"complete")

    def test_missing_truncated_or_wrong_shape_data_fails_before_training(self):
        (self.root / "cloud.npy").unlink()
        with self.assertRaisesRegex(ValueError, "Missing bitmap"):
            self.load()
        np.save(self.root / "cloud.npy", np.zeros((10, 784), np.uint8))
        with self.assertRaisesRegex(ValueError, "need 21"):
            self.load()
        np.save(self.root / "cloud.npy", np.zeros((30, 28, 28), np.uint8))
        with self.assertRaisesRegex(ValueError, "expected uint8"):
            self.load()

    def test_resume_rejects_label_order_or_optimizer_schedule_changes(self):
        config = training_config(arguments([]), self.load())
        validate_resume(config, dict(config))
        for key, changed in (("categories", list(reversed(config["categories"]))),
                             ("epochs", 60), ("batch", 128), ("seed", 7)):
            with self.subTest(key=key):
                new = dict(config, **{key: changed})
                with self.assertRaisesRegex(ValueError, key):
                    validate_resume(config, new)

    def test_progress_file_can_be_replaced_without_partial_json(self):
        import json
        path = self.root / "progress.json"
        write_json(path, {"completed_epochs": 1})
        write_json(path, {"completed_epochs": 2})
        self.assertEqual(json.loads(path.read_text())["completed_epochs"], 2)
        self.assertFalse(path.with_suffix(".json.tmp").exists())

    def test_missing_tensorflow_fails_before_loading_data_or_creating_a_run(self):
        runs = self.root / "runs"
        errors = io.StringIO()
        with patch("tools.train_windows.importlib.util.find_spec", return_value=None), \
                contextlib.redirect_stderr(errors):
            self.assertEqual(main(["--runs-dir", str(runs)]), 1)
        self.assertIn("TensorFlow is missing", errors.getvalue())
        self.assertFalse(runs.exists())

    def test_logging_shutdown_after_training_log_closed(self):
        console, log = io.StringIO(), io.StringIO()
        stream = Tee(console, log)
        log.close()
        stream.close()
        self.assertFalse(console.closed)

    def test_old_tensorflow_is_rejected_before_training(self):
        incompatible = SimpleNamespace(__version__="2.9.0", keras=None)
        with patch.dict("sys.modules", {"tensorflow": incompatible}):
            with self.assertRaisesRegex(ValueError, "requires TensorFlow 2.10"):
                train(arguments([]), self.root, self.load())


if __name__ == "__main__":
    unittest.main()
