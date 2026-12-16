"""你训练的模型接入游戏的地方。

训练：在显卡电脑上运行 tools/train_model.py（TensorFlow），会生成
    models/weights/doodle_cnn.npz     游戏用的权重（纯 numpy 推理，游戏这边不需要装 TensorFlow）
    models/weights/doodle_cnn.keras   完整的 Keras 模型（留着继续训练 / 分析用，游戏不读）
把 doodle_cnn.npz 放到本机的 models/weights/ 里，settings.RECOGNIZER = "auto" 时游戏会自动改用这个模型。

输入：drawing.to_bitmap(28)，和 data/quickdraw/numpy_bitmap/*.npy 的一行同格式（黑底白线，居中）。
输出：ranking = 在 candidates（候选类别）和 scribble（随机涂鸦）里做 softmax 的概率；
      similarity = 特征与该类别中心的余弦相似度，用留出数据校准到 0~1（决定“形似”加成，见 game/drawing/quality.py）。
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional, Sequence

import numpy as np

from game.recognition.base import Drawing, RecognitionResult, Recognizer
from game.recognition.preprocess import strokes_to_bitmap

WEIGHTS = Path(__file__).parent / "weights" / "doodle_cnn.npz"


class MyModelRecognizer(Recognizer):
    name = "my-model"

    @classmethod
    def is_available(cls) -> bool:
        return WEIGHTS.exists()

    def __init__(self, categories: Sequence[str]):
        sys.path.insert(0, str(Path(__file__).parent))
        from numpy_cnn import NumpyCNN
        self.net = NumpyCNN(WEIGHTS)
        super().__init__(self.net.categories)          # 模型输出的类别顺序
        missing = sorted(set(categories) - set(self.net.categories))
        if missing:
            print(f"[my_model] 警告：模型没有训练这些类别，游戏里画它们会认不出来：{missing}\n"
                  f"           在显卡电脑上重新运行 tools/train_model.py 即可（会自动包含所有类别）")

    def predict(self, drawing: Drawing, candidates: Optional[Sequence[str]] = None) -> RecognitionResult:
        qd = drawing.to_quickdraw()
        early = self.check_strokes(qd)
        if early is not None:
            return early
        x = strokes_to_bitmap(qd).astype(np.float32)[None] / 255.0
        logits, emb = self.net.forward(x)
        sims = self.net.similarity(emb)[0]
        idx = self.candidate_indices(candidates)
        if not idx:
            return RecognitionResult([], {})
        z = logits[0, idx]
        p = np.exp(z - z.max())
        p /= p.sum()
        ranking = sorted(((self.categories[i], float(pi)) for i, pi in zip(idx, p)), key=lambda kv: -kv[1])
        return RecognitionResult(ranking, {self.categories[i]: float(sims[i]) for i in idx})
