#!/usr/bin/env python3
"""
Batch-standardize ESP32, Arduino, and Raspberry Pi product images.

Expected input:
  raw_esp32/
  raw_arduino/
  raw_raspberry-pi/

Output:
  public/images/esp32/
  public/images/arduino/
  public/images/raspberry-pi/

This script does NOT download or generate product photos. Put the authentic
source images in the matching raw_* folders first.

Install:
  python -m pip install Pillow

Run from your project root:
  python prepare_device_images.py
"""

from pathlib import Path
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parent

CONFIG = {
    "esp32": ROOT / "raw_esp32",
    "arduino": ROOT / "raw_arduino",
    "raspberry-pi": ROOT / "raw_raspberry-pi",
}

OUTPUT_ROOT = ROOT / "public" / "images"
CANVAS_SIZE = (1200, 900)
BACKGROUND = (250, 249, 246, 255)  # #FAF9F6
MAX_IMAGE_FRACTION = 0.72
SHADOW_COLOR = (35, 30, 25, 65)
SHADOW_OFFSET = (0, 18)
SHADOW_BLUR = 18
WEBP_QUALITY = 85
SUPPORTED = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}


def safe_stem(path: Path) -> str:
    """Keep readable names while making them web-path friendly."""
    name = path.stem.strip().lower()
    name = name.replace(" ", "-")
    return "".join(ch if ch.isalnum() or ch in "-_." else "-" for ch in name)


def make_shadow(image: Image.Image, canvas_size, position):
    """Create a soft shadow using the source alpha (or full rectangle)."""
    shadow_layer = Image.new("RGBA", canvas_size, (0, 0, 0, 0))

    if "A" in image.getbands():
        alpha = image.getchannel("A")
    else:
        alpha = Image.new("L", image.size, 255)

    shadow_color_layer = Image.new("RGBA", image.size, SHADOW_COLOR)
    shadow_color_layer.putalpha(alpha.point(lambda value: value * SHADOW_COLOR[3] // 255))

    shadow_x = position[0] + SHADOW_OFFSET[0]
    shadow_y = position[1] + SHADOW_OFFSET[1]
    shadow_layer.alpha_composite(shadow_color_layer, (shadow_x, shadow_y))
    return shadow_layer.filter(ImageFilter.GaussianBlur(SHADOW_BLUR))


def process_one(src_path: Path, out_path: Path):
    with Image.open(src_path) as opened:
        # Use the first frame if an animated image is supplied.
        opened.seek(0)
        image = opened.convert("RGBA")

    # Resize proportionally without stretching.
    max_w = int(CANVAS_SIZE[0] * MAX_IMAGE_FRACTION)
    max_h = int(CANVAS_SIZE[1] * MAX_IMAGE_FRACTION)
    image.thumbnail((max_w, max_h), Image.Resampling.LANCZOS)

    x = (CANVAS_SIZE[0] - image.width) // 2
    y = (CANVAS_SIZE[1] - image.height) // 2

    canvas = Image.new("RGBA", CANVAS_SIZE, BACKGROUND)
    canvas = Image.alpha_composite(canvas, make_shadow(image, CANVAS_SIZE, (x, y)))
    canvas.alpha_composite(image, (x, y))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(
        out_path,
        "WEBP",
        quality=WEBP_QUALITY,
        method=6,
    )


def main():
    total = 0
    missing_folders = []
    errors = []

    for category, source_dir in CONFIG.items():
        output_dir = OUTPUT_ROOT / category
        output_dir.mkdir(parents=True, exist_ok=True)

        if not source_dir.is_dir():
            missing_folders.append(source_dir)
            print(f"[MISSING FOLDER] {source_dir}")
            continue

        files = sorted(
            p for p in source_dir.iterdir()
            if p.is_file() and p.suffix.lower() in SUPPORTED
        )

        print(f"\n{category}: found {len(files)} source image(s)")

        for src_path in files:
            out_path = output_dir / f"{safe_stem(src_path)}.webp"
            try:
                process_one(src_path, out_path)
                total += 1
                print(f"  OK  {src_path.name} -> {out_path.relative_to(ROOT)}")
            except Exception as exc:
                errors.append((src_path, str(exc)))
                print(f"  ERROR {src_path.name}: {exc}")

    print("\n========== SUMMARY ==========")
    print(f"Successfully created: {total} WebP image(s)")
    print(f"Missing input folders: {len(missing_folders)}")
    print(f"Failed images: {len(errors)}")
    print("Expected output folders:")
    for category in CONFIG:
        print(f"  {OUTPUT_ROOT / category}")

    if total == 0:
        print("\nNo images were processed. Add image files to the raw_* folders.")
    if errors:
        print("\nCheck the error messages above and retry those source files.")


if __name__ == "__main__":
    main()
