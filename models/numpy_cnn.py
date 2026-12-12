"""纯 numpy 的 CNN 推理：读取 tools/train_model.py 导出的 models/weights/doodle_cnn.npz。

游戏这边不需要装 TensorFlow。训练时（TensorFlow）和这里用的是同一个网络结构：
导出时把 BatchNorm 折叠进卷积的权重和偏置，并把每一层写进 npz 的 "arch"（JSON），这里按顺序执行。

arch 里的操作：
    {"op": "conv", "k": "conv0"}       3x3 卷积（same padding）+ 偏置 + ReLU（BN 已折叠）
    {"op": "pool"}                      2x2 最大池化
    {"op": "gap"}                       全局平均池化
    {"op": "dense", "k": "embed", "relu": true}   全连接（这一层的输出 = 特征向量 embedding）
    {"op": "dense", "k": "logits", "relu": false} 输出层
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view


def _conv3x3(x: np.ndarray, w: np.ndarray, b: np.ndarray) -> np.ndarray:
    """x (N, H, W, Cin)，w (3, 3, Cin, Cout)（Keras 的排列），same padding。"""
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
        # 相似度校准：特征与类别中心的余弦相似度，lo = 别的类别的中位数（≈ 乱画），hi = 本类 85% 分位（≈ 画得很好）
        self.centroids = z["centroids"].astype(np.float32)        # (C, D)，已 L2 归一化
        self.lo = z["sim_lo"].astype(np.float32)
        self.hi = z["sim_hi"].astype(np.float32)
        self.meta = json.loads(str(z["meta"])) if "meta" in z.files else {}

    def forward(self, x: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """x (N, 28, 28) float32 0~1 -> (logits (N, C), embedding (N, D))。"""
        with np.errstate(all="ignore"):              # macOS 上 numpy 2.0 的 matmul 会误报溢出警告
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
        """embedding (N, D) -> 每个类别的相似度 (N, C)，0~1。"""
        e = emb / (np.linalg.norm(emb, axis=1, keepdims=True) + 1e-9)
        with np.errstate(all="ignore"):
            cos = e @ self.centroids.T
        return np.clip((cos - self.lo) / np.maximum(self.hi - self.lo, 1e-6), 0.0, 1.0)
