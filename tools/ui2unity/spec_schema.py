from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal


NodeType = Literal["image", "text", "container"]


@dataclass(frozen=True)
class Rect:
    """Pixel rect in source image space (origin: top-left)."""

    x: float
    y: float
    w: float
    h: float


@dataclass(frozen=True)
class RGBA:
    r: int
    g: int
    b: int
    a: int = 255


@dataclass(frozen=True)
class TextStyle:
    text: str
    font_size: int
    color: RGBA
    align: Literal["left", "center", "right"] = "left"


@dataclass(frozen=True)
class ImageStyle:
    slice_path: str  # relative path under output folder, e.g. "slices/xxx.png"


@dataclass(frozen=True)
class Node:
    id: str
    name: str
    type: NodeType
    rect: Rect
    z: int
    style: dict[str, Any]
    children: list[str] | None = None


@dataclass(frozen=True)
class CanvasSpec:
    width: int
    height: int


@dataclass(frozen=True)
class UISpec:
    schema_version: int
    source_image: str
    canvas: CanvasSpec
    nodes: list[Node]


