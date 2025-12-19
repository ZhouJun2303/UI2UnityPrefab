from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from .paddle_ocr import OCRText


@dataclass(frozen=True)
class DetectedImageBlock:
    x: int
    y: int
    w: int
    h: int
    area: int


def quad_aabb(quad: list[tuple[float, float]]) -> tuple[int, int, int, int]:
    xs = [p[0] for p in quad]
    ys = [p[1] for p in quad]
    x0, x1 = int(np.floor(min(xs))), int(np.ceil(max(xs)))
    y0, y1 = int(np.floor(min(ys))), int(np.ceil(max(ys)))
    return x0, y0, max(1, x1 - x0), max(1, y1 - y0)


def build_text_mask(shape_hw: tuple[int, int], ocr: list[OCRText], pad: int = 2) -> np.ndarray:
    h, w = shape_hw
    mask = np.zeros((h, w), dtype=np.uint8)
    for t in ocr:
        x, y, ww, hh = quad_aabb(t.quad)
        x0 = max(0, x - pad)
        y0 = max(0, y - pad)
        x1 = min(w, x + ww + pad)
        y1 = min(h, y + hh + pad)
        mask[y0:y1, x0:x1] = 255
    return mask


def detect_image_blocks(
    image_bgr: np.ndarray,
    ocr: list[OCRText],
    min_area_ratio: float = 0.0008,
    max_area_ratio: float = 0.8,
    text_mask_pad: int = 3,
    canny_low: int = 40,
    canny_high: int = 140,
    dilate_iter: int = 1,
    close_iter: int = 2,
) -> list[DetectedImageBlock]:
    """
    Detect non-text UI blocks by contouring after removing text regions.

    This is heuristic but works surprisingly well for many flat UI comps.
    """
    h, w = image_bgr.shape[:2]
    img_gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)

    # Edge-ish map
    blur = cv2.GaussianBlur(img_gray, (3, 3), 0)
    edges = cv2.Canny(blur, int(canny_low), int(canny_high))

    # remove OCR regions from consideration
    text_mask = build_text_mask((h, w), ocr, pad=int(text_mask_pad))
    edges[text_mask > 0] = 0

    # connect edges
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
    edges = cv2.dilate(edges, kernel, iterations=max(0, int(dilate_iter)))
    edges = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, kernel, iterations=max(0, int(close_iter)))

    contours, _hier = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    blocks: list[DetectedImageBlock] = []
    img_area = float(h * w)
    min_area = img_area * float(min_area_ratio)
    max_area = img_area * float(max_area_ratio)

    for c in contours:
        x, y, ww, hh = cv2.boundingRect(c)
        area = int(ww * hh)
        if area < min_area or area > max_area:
            continue

        # reject thin lines
        if ww < 6 or hh < 6:
            continue

        blocks.append(DetectedImageBlock(x=x, y=y, w=ww, h=hh, area=area))

    # De-duplicate by IoU / containment (simple containment pruning)
    blocks.sort(key=lambda b: b.area, reverse=True)
    kept: list[DetectedImageBlock] = []
    for b in blocks:
        contained = False
        for k in kept:
            if b.x >= k.x and b.y >= k.y and (b.x + b.w) <= (k.x + k.w) and (b.y + b.h) <= (k.y + k.h):
                contained = True
                break
        if not contained:
            kept.append(b)

    # return small->large for stable z
    kept.sort(key=lambda b: (b.y, b.x, b.area))
    return kept


def estimate_text_color_rgba(image_bgr: np.ndarray, quad: list[tuple[float, float]]) -> tuple[int, int, int, int]:
    """
    Estimate text color by sampling inside the AABB and taking median of high-gradient pixels
    (text strokes usually contribute most edges).
    Returns RGBA.
    """
    h, w = image_bgr.shape[:2]
    x, y, ww, hh = quad_aabb(quad)
    x0 = max(0, x)
    y0 = max(0, y)
    x1 = min(w, x + ww)
    y1 = min(h, y + hh)
    patch = image_bgr[y0:y1, x0:x1]
    if patch.size == 0:
        return (0, 0, 0, 255)

    patch_f = patch.astype(np.float32)
    gray = cv2.cvtColor(patch, cv2.COLOR_BGR2GRAY).astype(np.float32)

    # gradient magnitude (text strokes usually contribute most edges)
    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    mag = cv2.magnitude(gx, gy)

    flat_mag = mag.reshape(-1)
    flat_bgr = patch_f.reshape(-1, 3)
    flat_lum = gray.reshape(-1)

    if flat_mag.size < 16:
        bgr = np.median(flat_bgr, axis=0)
    else:
        # keep top 20% edges
        q = float(np.quantile(flat_mag, 0.80))
        edge_bgr = flat_bgr[flat_mag >= q]
        edge_lum = flat_lum[flat_mag >= q]
        if edge_bgr.size == 0:
            edge_bgr = flat_bgr
            edge_lum = flat_lum

        # Split edge pixels into two groups by luminance and pick the group
        # that contrasts most with the patch median (background-ish).
        bg_lum = float(np.median(flat_lum))
        cut = float(np.median(edge_lum))
        g0 = edge_bgr[edge_lum <= cut]
        g1 = edge_bgr[edge_lum > cut]
        if g0.size == 0 or g1.size == 0:
            chosen = edge_bgr
        else:
            m0 = float(np.mean(edge_lum[edge_lum <= cut]))
            m1 = float(np.mean(edge_lum[edge_lum > cut]))
            chosen = g0 if abs(m0 - bg_lum) >= abs(m1 - bg_lum) else g1

        bgr = np.median(chosen, axis=0)

    b, g, r = [int(np.clip(v, 0, 255)) for v in bgr]
    return (r, g, b, 255)


def estimate_font_size(quad: list[tuple[float, float]]) -> int:
    # rough: use AABB height as font size
    _x, _y, _w, h = quad_aabb(quad)
    return max(10, min(200, int(round(h * 0.85))))


