from __future__ import annotations

from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image

from .paddle_ocr import OCRText
from .spec_schema import Rect
from .utils import ensure_dir, normalize_path_sep, safe_filename, write_json
from .vision_layout import DetectedImageBlock, estimate_font_size, estimate_text_color_rgba, quad_aabb


def _rect_dict(r: Rect) -> dict[str, float]:
    return {"x": float(r.x), "y": float(r.y), "w": float(r.w), "h": float(r.h)}


def _rgba_dict(rgba: tuple[int, int, int, int]) -> dict[str, int]:
    r, g, b, a = rgba
    return {"r": int(r), "g": int(g), "b": int(b), "a": int(a)}


def _save_png_rgba(path: Path, rgba: np.ndarray) -> None:
    ensure_dir(path.parent)
    Image.fromarray(rgba, mode="RGBA").save(path)


def _simple_alpha_from_bg(crop_bgr: np.ndarray) -> np.ndarray:
    """
    Create a naive alpha by assuming the most common border color is background.
    This is a heuristic: good for flat comps with solid backgrounds.
    """
    h, w = crop_bgr.shape[:2]
    border = np.concatenate(
        [
            crop_bgr[0:1, :, :].reshape(-1, 3),
            crop_bgr[-1:, :, :].reshape(-1, 3),
            crop_bgr[:, 0:1, :].reshape(-1, 3),
            crop_bgr[:, -1:, :].reshape(-1, 3),
        ],
        axis=0,
    )
    # approximate mode by rounding and using bincount on packed ints
    b = (border[:, 0] // 8).astype(np.int32)
    g = (border[:, 1] // 8).astype(np.int32)
    r = (border[:, 2] // 8).astype(np.int32)
    key = (r << 10) | (g << 5) | b
    mode_key = int(np.bincount(key).argmax())
    br = ((mode_key >> 10) & 31) * 8 + 4
    bg = ((mode_key >> 5) & 31) * 8 + 4
    bb = (mode_key & 31) * 8 + 4
    bg_bgr = np.array([bb, bg, br], dtype=np.uint8)

    diff = np.linalg.norm(crop_bgr.astype(np.int16) - bg_bgr.astype(np.int16), axis=2)
    # pixels close to bg => transparent
    alpha = np.clip((diff - 8) * 16, 0, 255).astype(np.uint8)
    rgba = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2RGBA)
    rgba[:, :, 3] = alpha
    return rgba


def export_ui_spec(
    *,
    source_image_path: str,
    image_bgr: np.ndarray,
    ocr: list[OCRText],
    blocks: list[DetectedImageBlock],
    out_dir: str,
    write_debug: bool = True,
) -> Path:
    out_root = Path(out_dir)
    slices_dir = ensure_dir(out_root / "slices")
    debug_dir = ensure_dir(out_root / "debug")

    h, w = image_bgr.shape[:2]

    nodes: list[dict[str, Any]] = []
    z = 0

    # 1) image blocks (non-text)
    for i, b in enumerate(blocks):
        crop = image_bgr[b.y : b.y + b.h, b.x : b.x + b.w]
        rgba = _simple_alpha_from_bg(crop)
        fname = safe_filename(f"img_{i:03d}_{b.x}_{b.y}_{b.w}x{b.h}.png")
        rel = normalize_path_sep(str(Path("slices") / fname))
        _save_png_rgba(slices_dir / fname, rgba)
        nodes.append(
            {
                "id": f"img_{i:03d}",
                "name": f"Image_{i:03d}",
                "type": "image",
                "rect": _rect_dict(Rect(x=b.x, y=b.y, w=b.w, h=b.h)),
                "z": z,
                "style": {"slice_path": rel},
                "children": None,
            }
        )
        z += 1

    # 2) text nodes
    for i, t in enumerate(ocr):
        x, y, ww, hh = quad_aabb(t.quad)
        rgba = estimate_text_color_rgba(image_bgr, t.quad)
        font_size = estimate_font_size(t.quad)
        nodes.append(
            {
                "id": f"txt_{i:03d}",
                "name": f"Text_{i:03d}",
                "type": "text",
                "rect": _rect_dict(Rect(x=x, y=y, w=ww, h=hh)),
                "z": z,
                "style": {
                    "text": t.text,
                    "conf": float(t.conf),
                    "font_size": int(font_size),
                    "color": _rgba_dict(rgba),
                    "align": "left",
                },
                "children": None,
            }
        )
        z += 1

    spec: dict[str, Any] = {
        "schema_version": 1,
        "source_image": normalize_path_sep(source_image_path),
        "canvas": {"width": int(w), "height": int(h)},
        "nodes": nodes,
    }

    # debug overlay
    if write_debug:
        dbg = image_bgr.copy()
        for t in ocr:
            x, y, ww, hh = quad_aabb(t.quad)
            cv2.rectangle(dbg, (x, y), (x + ww, y + hh), (0, 255, 0), 2)
        for b in blocks:
            cv2.rectangle(dbg, (b.x, b.y), (b.x + b.w, b.y + b.h), (255, 0, 0), 2)
        cv2.imwrite(str(debug_dir / "overlay.png"), dbg)

    out_json = out_root / "ui_spec.json"
    write_json(out_json, spec)
    return out_json


