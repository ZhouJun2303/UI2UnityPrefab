from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2

from .export_spec import export_ui_spec
from .paddle_ocr import run_paddle_ocr
from .vision_layout import detect_image_blocks


@dataclass(frozen=True)
class PipelineOptions:
    lang: str = "ch"
    slice: bool = True
    write_debug: bool = True
    include_text: bool = True
    include_images: bool = True
    ocr_conf_threshold: float = 0.3
    # image block detection tuning
    min_area_ratio: float = 0.0008
    max_area_ratio: float = 0.8
    text_mask_pad: int = 3
    canny_low: int = 40
    canny_high: int = 140
    dilate_iter: int = 1
    close_iter: int = 2


def run_pipeline(input_image: str, out_dir: str, opts: PipelineOptions) -> Path:
    img_path = Path(input_image)
    if not img_path.exists():
        raise FileNotFoundError(str(img_path))

    image_bgr = cv2.imread(str(img_path), cv2.IMREAD_COLOR)
    if image_bgr is None:
        raise ValueError(f"无法读取图片：{img_path}")

    ocr = run_paddle_ocr(image_bgr, lang=opts.lang)
    if opts.ocr_conf_threshold > 0:
        ocr = [t for t in ocr if float(t.conf) >= float(opts.ocr_conf_threshold)]

    blocks = detect_image_blocks(
        image_bgr,
        ocr,
        min_area_ratio=float(opts.min_area_ratio),
        max_area_ratio=float(opts.max_area_ratio),
        text_mask_pad=int(opts.text_mask_pad),
        canny_low=int(opts.canny_low),
        canny_high=int(opts.canny_high),
        dilate_iter=int(opts.dilate_iter),
        close_iter=int(opts.close_iter),
    )

    # 当前版本始终切图（后续可用 opts.slice 控制）
    out_json = export_ui_spec(
        source_image_path=str(img_path),
        image_bgr=image_bgr,
        ocr=ocr if opts.include_text else [],
        blocks=blocks if (opts.include_images and opts.slice) else [],
        out_dir=out_dir,
        write_debug=opts.write_debug,
    )
    return out_json


