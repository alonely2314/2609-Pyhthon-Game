"""Run the exported CNN in NumPy.

The archive stores layer order in 'arch'. The exporter folds batch
normalization into the convolution weights and biases.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view


def _conv3x3(x: np.ndarray, w: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Apply a (3, 3, Cin, Cout) kernel to NHWC input with same padding."""
    n, h, wd, cin = x.shape
    xp = np.pad(x, ((0, 0), (1, 1), (1, 1), (0, 0)))
    patches = sliding_window_view(xp, (3, 3), axis=(1, 2))          # (N, H, W, Cin, 3, 3)
    patches = patches.transpose(0, 1, 2, 4, 5, 3).reshape(n * h * wd, 9 * cin)
    out = patches @ w.reshape(9 * cin, -1) + b
    return out.reshape(n, h, wd, -1)


def _pool2(x: np.ndarray) -> np.ndarray:
    n, h, w, c = x.shape
    return x[:, : h // 2 * 2, : w // 2 * 2].reshape(n, h // 2, 2, w // 2, 2, c).max(axis=(2, 4))


class NumpyCNN:
    def __init__(self, path: Path):
        z = np.load(path, allow_pickle=False)
        self.arch: List[Dict] = json.loads(str(z["arch"]))
        self.categories: List[str] = json.loads(str(z["categories"]))
        self.w = {k: z[k].astype(np.float32) for k in z.files if k.endswith(("_w", "_b"))}
        self.centroids = z["centroids"].astype(np.float32)  # One unit vector per class.
        self.lo = z["sim_lo"].astype(np.float32)
        self.hi = z["sim_hi"].astype(np.float32)
        self.meta = json.loads(str(z["meta"])) if "meta" in z.files else {}

    def forward(self, x: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """Return logits (N, C) and embeddings (N, D) for N 28x28 images in [0, 1]."""
        # NumPy 2.0 on macOS can report spurious overflows in matrix products.
        with np.errstate(all="ignore"):
            return self._forward(x)

    def _forward(self, x: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        h = x.astype(np.float32)[..., None]
        emb = None
        for layer in self.arch:
            op = layer["op"]
            if op == "conv":
                h = np.maximum(_conv3x3(h, self.w[layer["k"] + "_w"], self.w[layer["k"] + "_b"]), 0)
            elif op == "pool":
                h = _pool2(h)
            elif op == "gap":
                h = h.mean(axis=(1, 2))
            elif op == "dense":
                h = h @ self.w[layer["k"] + "_w"] + self.w[layer["k"] + "_b"]
                if layer.get("relu"):
                    h = np.maximum(h, 0)
                if layer["k"] == "embed":
                    emb = h
            else:
                raise ValueError(f"unknown op {op}")
        return h, emb

    def similarity(self, emb: np.ndarray) -> np.ndarray:
        """Scale cosine similarities to [0, 1] using the bounds for each class."""
        e = emb / (np.linalg.norm(emb, axis=1, keepdims=True) + 1e-9)
        with np.errstate(all="ignore"):
            cos = e @ self.centroids.T
        return np.clip((cos - self.lo) / np.maximum(self.hi - self.lo, 1e-6), 0.0, 1.0)
