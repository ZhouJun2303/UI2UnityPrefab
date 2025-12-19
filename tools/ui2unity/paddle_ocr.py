from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import os


@dataclass(frozen=True)
class OCRText:
    text: str
    conf: float
    # quad: list of 4 points (x,y) in pixel space
    quad: list[tuple[float, float]]


def _quad_to_aabb(quad: list[tuple[float, float]]) -> tuple[float, float, float, float]:
    xs = [p[0] for p in quad]
    ys = [p[1] for p in quad]
    x0, x1 = min(xs), max(xs)
    y0, y1 = min(ys), max(ys)
    return x0, y0, (x1 - x0), (y1 - y0)


def run_paddle_ocr(image_bgr: np.ndarray, lang: str = "ch") -> list[OCRText]:
    """
    Returns list of OCRText in source image pixel space.

    This uses PaddleOCR python API (offline).
    """
    # Windows + CPU 下，部分 Paddle 版本会在 OneDNN/MKLDNN 融合算子上报错。
    # 默认禁用 MKLDNN 可显著提高稳定性（代价是稍慢一些）。
    os.environ.setdefault("FLAGS_use_mkldnn", "0")
    os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")

    # Lazy import to keep CLI startup fast and make dependency errors clearer.
    from paddleocr import PaddleOCR  # type: ignore

    ocr = PaddleOCR(
        use_angle_cls=True,
        lang=lang,
        show_log=False,
    )
    result: Any = ocr.ocr(image_bgr, cls=True)
    out: list[OCRText] = []
    # result: [ [ [quad], (text, conf) ], ... ]
    for line in (result[0] if result else []):
        quad = line[0]
        text, conf = line[1]
        quad_t = [(float(p[0]), float(p[1])) for p in quad]
        out.append(OCRText(text=str(text), conf=float(conf), quad=quad_t))

    # sort roughly top-to-bottom, left-to-right for stability
    out.sort(key=lambda t: (_quad_to_aabb(t.quad)[1], _quad_to_aabb(t.quad)[0]))
    return out


