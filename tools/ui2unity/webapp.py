from __future__ import annotations

import base64
import io
import json
import shutil
import tempfile
import uuid
from pathlib import Path

import cv2
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from .pipeline import PipelineOptions, run_pipeline


APP_TITLE = "UI2UnityPrefab - 本地离线转换"


def _read_text(p: Path) -> str:
    return p.read_text(encoding="utf-8")


def _b64_png(path: Path) -> str | None:
    if not path.exists():
        return None
    data = path.read_bytes()
    return base64.b64encode(data).decode("ascii")


def _zip_dir(src_dir: Path, zip_path: Path) -> None:
    # shutil.make_archive expects base_name without extension
    base = str(zip_path.with_suffix(""))
    archive = shutil.make_archive(base, "zip", root_dir=str(src_dir))
    # ensure naming as requested
    if Path(archive) != zip_path:
        shutil.move(archive, zip_path)


app = FastAPI(title=APP_TITLE)

WEB_DIR = Path(__file__).resolve().parents[2] / "web"
if WEB_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")

JOBS_ROOT = Path(tempfile.gettempdir()) / "ui2unityprefab_jobs"
JOBS_ROOT.mkdir(parents=True, exist_ok=True)


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    index_path = WEB_DIR / "index.html"
    if not index_path.exists():
        return "<html><body><h3>缺少 web/index.html</h3></body></html>"
    return _read_text(index_path)


@app.post("/api/process")
async def process(
    image: UploadFile = File(...),
    lang: str = Form("ch"),
    debug: bool = Form(True),
    include_text: bool = Form(True),
    include_images: bool = Form(True),
    ocr_conf: float = Form(0.3),
    min_area_ratio: float = Form(0.0008),
    max_area_ratio: float = Form(0.8),
    text_pad: int = Form(3),
    canny_low: int = Form(40),
    canny_high: int = Form(140),
    dilate_iter: int = Form(1),
    close_iter: int = Form(2),
) -> dict:
    if not image.filename:
        raise HTTPException(status_code=400, detail="未选择图片")

    suffix = Path(image.filename).suffix.lower()
    if suffix not in [".png", ".jpg", ".jpeg", ".webp", ".bmp"]:
        raise HTTPException(status_code=400, detail=f"不支持的图片格式：{suffix}")

    job_id = uuid.uuid4().hex
    job_dir = JOBS_ROOT / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    in_path = job_dir / f"input{suffix}"
    out_dir = job_dir / "out"
    out_dir.mkdir(parents=True, exist_ok=True)

    data = await image.read()
    in_path.write_bytes(data)

    # sanity read
    img = cv2.imread(str(in_path), cv2.IMREAD_COLOR)
    if img is None:
        raise HTTPException(status_code=400, detail="图片读取失败（可能文件损坏）")

    opts = PipelineOptions(
        lang=lang,
        slice=True,
        write_debug=debug,
        include_text=include_text,
        include_images=include_images,
        ocr_conf_threshold=float(ocr_conf),
        min_area_ratio=float(min_area_ratio),
        max_area_ratio=float(max_area_ratio),
        text_mask_pad=int(text_pad),
        canny_low=int(canny_low),
        canny_high=int(canny_high),
        dilate_iter=int(dilate_iter),
        close_iter=int(close_iter),
    )
    out_json = run_pipeline(str(in_path), str(out_dir), opts)

    overlay_b64 = _b64_png(out_dir / "debug" / "overlay.png") if debug else None
    spec_text = _read_text(out_json)
    spec = json.loads(spec_text)

    zip_path = job_dir / "result.zip"
    _zip_dir(out_dir, zip_path)

    return {
        "job_id": job_id,
        "spec": spec,
        "overlay_png_base64": overlay_b64,
        "download_zip_url": f"/api/download/{job_id}",
    }


@app.get("/api/download/{job_id}")
def download(job_id: str):
    zip_path = JOBS_ROOT / job_id / "result.zip"
    if not zip_path.exists():
        raise HTTPException(status_code=404, detail="任务不存在或已被清理")
    return FileResponse(
        str(zip_path),
        filename=f"ui2unity_{job_id}.zip",
        media_type="application/zip",
    )


