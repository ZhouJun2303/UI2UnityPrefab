from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def make_demo(path: str) -> None:
    w, h = 1080, 1920
    img = Image.new("RGB", (w, h), (245, 245, 245))
    d = ImageDraw.Draw(img)

    # header
    d.rectangle([0, 0, w, 160], fill=(30, 144, 255))
    d.rectangle([40, 40, 120, 120], fill=(255, 255, 255))

    # card
    d.rounded_rectangle([60, 220, w - 60, 620], radius=24, fill=(255, 255, 255))
    d.rectangle([90, 270, 320, 500], fill=(220, 220, 220))
    d.rectangle([350, 270, w - 100, 330], fill=(240, 240, 240))
    d.rectangle([350, 350, w - 180, 400], fill=(240, 240, 240))
    d.rounded_rectangle([350, 430, 600, 510], radius=18, fill=(30, 144, 255))

    # text (best-effort with default font)
    try:
        font = ImageFont.truetype("arial.ttf", 44)
        font_small = ImageFont.truetype("arial.ttf", 34)
    except Exception:
        font = ImageFont.load_default()
        font_small = ImageFont.load_default()

    d.text((150, 55), "DEMO", fill=(255, 255, 255), font=font)
    d.text((350, 280), "Title Example", fill=(20, 20, 20), font=font)
    d.text((350, 355), "Subtitle / description", fill=(90, 90, 90), font=font_small)
    d.text((405, 450), "Button", fill=(255, 255, 255), font=font_small)

    Path(path).parent.mkdir(parents=True, exist_ok=True)
    img.save(path)


if __name__ == "__main__":
    make_demo("demo/demo.png")
    print("Wrote demo/demo.png")


