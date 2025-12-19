from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import numpy as np


def ensure_dir(p: str | Path) -> Path:
    pp = Path(p)
    pp.mkdir(parents=True, exist_ok=True)
    return pp


def write_json(path: str | Path, data: Any) -> None:
    path = Path(path)
    ensure_dir(path.parent)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def clamp_int(x: float, lo: int, hi: int) -> int:
    return int(max(lo, min(hi, round(x))))


def safe_filename(name: str) -> str:
    bad = '<>:"/\\|?*\n\r\t'
    out = "".join("_" if c in bad else c for c in name)
    out = out.strip().strip(".")
    return out or "untitled"


def normalize_path_sep(p: str) -> str:
    return p.replace("\\", "/")


def crop_rgba(image_rgba: np.ndarray, x: int, y: int, w: int, h: int) -> np.ndarray:
    return image_rgba[y : y + h, x : x + w].copy()


def is_mostly_transparent(rgba: np.ndarray, alpha_threshold: int = 8, ratio: float = 0.95) -> bool:
    a = rgba[:, :, 3]
    return float(np.mean(a <= alpha_threshold)) >= ratio


def which(cmd: str) -> str | None:
    # simple PATH lookup
    for p in os.environ.get("PATH", "").split(os.pathsep):
        cand = Path(p) / cmd
        if cand.exists():
            return str(cand)
        if os.name == "nt":
            cand_exe = Path(p) / f"{cmd}.exe"
            if cand_exe.exists():
                return str(cand_exe)
    return None


