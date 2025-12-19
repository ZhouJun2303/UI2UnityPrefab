from __future__ import annotations

import argparse
from pathlib import Path

from .pipeline import PipelineOptions, run_pipeline


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="效果图 -> Unity UI Prefab（离线）: 先导出 JSON+切图")
    p.add_argument("--input", required=True, help="输入效果图路径（png/jpg）")
    p.add_argument("--out", required=True, help="输出目录（会写 ui_spec.json / slices / debug）")
    p.add_argument("--lang", default="ch", help="PaddleOCR 语言：ch/en/japan/korean/...（默认 ch）")
    p.add_argument("--slice", action="store_true", help="导出图块切图（当前版本默认会切图，保留该参数做兼容）")
    p.add_argument("--no-debug", action="store_true", help="不输出 debug 可视化图片")
    p.add_argument("--no-text", action="store_true", help="不导出文字节点")
    p.add_argument("--no-images", action="store_true", help="不导出图片图块节点")
    p.add_argument("--ocr-conf", type=float, default=0.3, help="OCR 置信度阈值（低于该值的文本丢弃，默认 0.3）")
    p.add_argument("--min-area-ratio", type=float, default=0.0008, help="最小图块面积占比（默认 0.0008）")
    p.add_argument("--max-area-ratio", type=float, default=0.8, help="最大图块面积占比（默认 0.8）")
    p.add_argument("--text-pad", type=int, default=3, help="文本遮罩 padding（像素，默认 3）")
    p.add_argument("--canny-low", type=int, default=40, help="Canny 低阈值（默认 40）")
    p.add_argument("--canny-high", type=int, default=140, help="Canny 高阈值（默认 140）")
    p.add_argument("--dilate-iter", type=int, default=1, help="dilate 迭代次数（默认 1）")
    p.add_argument("--close-iter", type=int, default=2, help="close 迭代次数（默认 2）")
    return p


def main() -> None:
    args = build_parser().parse_args()
    opts = PipelineOptions(
        lang=args.lang,
        slice=bool(args.slice),
        write_debug=not bool(args.no_debug),
        include_text=not bool(args.no_text),
        include_images=not bool(args.no_images),
        ocr_conf_threshold=float(args.ocr_conf),
        min_area_ratio=float(args.min_area_ratio),
        max_area_ratio=float(args.max_area_ratio),
        text_mask_pad=int(args.text_pad),
        canny_low=int(args.canny_low),
        canny_high=int(args.canny_high),
        dilate_iter=int(args.dilate_iter),
        close_iter=int(args.close_iter),
    )
    out_json = run_pipeline(args.input, args.out, opts)
    print(f"[OK] 已输出：{out_json}")


if __name__ == "__main__":
    main()


