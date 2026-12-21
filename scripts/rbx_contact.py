"""Contact sheet from a finished video: one labelled panel per phase.

Frames are taken from the encoded MP4 (so fades, impact frames and grading
show as the viewer sees them), not from the render's PNGs.

    python rbx_contact.py video.mp4 --out sheet.jpg --title "Ice dragon" \
        --panels panels.json [--cols 4] [--fps 30]

panels.json is a list of [frame, "phase label"] pairs; frame N is the Nth
frame of the timeline (1-based, as Blender numbers them). Needs ffmpeg and
Pillow.
"""
import argparse
import json
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont


def grab(video, frame):
    """Frame `frame` (1-based) of `video` as a PIL image, decoded exactly."""
    cmd = ["ffmpeg", "-v", "error", "-i", video, "-vf", f"select=eq(n\\,{frame - 1})",
           "-vframes", "1", "-f", "image2pipe", "-vcodec", "png", "-"]
    out = subprocess.run(cmd, capture_output=True, check=True).stdout
    if not out:
        sys.exit(f"frame {frame} not found in {video}")
    from io import BytesIO
    return Image.open(BytesIO(out)).convert("RGB")


def font(size, bold=False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    try:
        return ImageFont.truetype(f"/usr/share/fonts/truetype/dejavu/{name}", size)
    except OSError:
        return ImageFont.load_default()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("--out", required=True)
    ap.add_argument("--panels", required=True, help="JSON file: [[frame, label], ...]")
    ap.add_argument("--title", default="")
    ap.add_argument("--cols", type=int, default=4)
    ap.add_argument("--fps", type=float, default=30.0)
    a = ap.parse_args()

    panels = json.load(open(a.panels))
    ims = [(grab(a.video, int(f)), int(f), lab) for f, lab in panels]
    w, h = ims[0][0].size
    s = 0.5 if w > 700 else 1.0
    tw, th = int(w * s), int(h * s)
    rows = (len(ims) + a.cols - 1) // a.cols
    pad, top = 34, 40
    sheet = Image.new("RGB", (a.cols * tw, rows * (th + pad) + top), (12, 12, 16))
    d = ImageDraw.Draw(sheet)
    d.text((10, 8), a.title, fill=(255, 255, 255), font=font(20, True))
    small = font(15)
    for i, (im, f, lab) in enumerate(ims):
        x, y = (i % a.cols) * tw, top + (i // a.cols) * (th + pad)
        sheet.paste(im.resize((tw, th)), (x, y))
        d.text((x + 6, y + th + 6), f"{f}  {lab}  ({(f - 1) / a.fps:.2f} s)", fill=(230, 230, 230), font=small)
    sheet.save(a.out, quality=88)
    print(f"{a.out}: {len(ims)} panels from {a.video}")


if __name__ == "__main__":
    main()
