#!/usr/bin/env python3
"""
Render the 21:9 (1680x720) Comfy Registry Banner directly from the real
707-node Rainbow COMFY workflow coordinates with subtle neon bloom.
"""
from __future__ import annotations

import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

REPO_ROOT = Path(__file__).resolve().parent.parent
WF_PATH = REPO_ROOT / "example_workflows" / "signal_707_broadcast_console.json"
OUT_BANNER = REPO_ROOT / "assets" / "signal_707_banner.jpg"


def hex_to_rgba(h: str, alpha: int = 255) -> tuple[int, int, int, int]:
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(ch * 2 for ch in h)
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), alpha)


def main() -> int:
    OUT_BANNER.parent.mkdir(parents=True, exist_ok=True)
    wf = json.loads(WF_PATH.read_text(encoding="utf-8"))
    nodes = wf["nodes"]
    links = wf["links"]
    groups = wf["groups"]
    node_by_id = {n["id"]: n for n in nodes}

    min_x = min(g["bounding"][0] for g in groups) - 180
    min_y = min(g["bounding"][1] for g in groups) - 180
    max_x = max(g["bounding"][0] + g["bounding"][2] for g in groups) + 180
    max_y = max(g["bounding"][1] + g["bounding"][3] for g in groups) + 180

    W, H = 1680, 720  # Exact 21:9 Comfy Registry Banner aspect ratio
    sx = (W - 96) / (max_x - min_x)
    sy = (H - 96) / (max_y - min_y)
    scale = min(sx, sy)
    ox = (W - (max_x - min_x) * scale) / 2.0 - min_x * scale
    oy = (H - (max_y - min_y) * scale) / 2.0 - min_y * scale

    def tx(x: float) -> float:
        return x * scale + ox

    def ty(y: float) -> float:
        return y * scale + oy

    bg_img = Image.new("RGBA", (W, H), (8, 11, 18, 255))
    grid_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grid_layer)
    for gx in range(0, W, 28):
        gd.line([(gx, 0), (gx, H)], fill=(255, 255, 255, 9), width=1)
    for gy in range(0, H, 28):
        gd.line([(0, gy), (W, gy)], fill=(255, 255, 255, 9), width=1)

    glow_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gld = ImageDraw.Draw(glow_layer)
    sharp_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sharp_layer)

    # Groups with soft neon frame glow
    for g in groups:
        gx, gy, gw, gh = g["bounding"]
        col = hex_to_rgba(g.get("color", "#2b4a78"), 40)
        border = hex_to_rgba(g.get("color", "#2b4a78"), 190)
        box = [tx(gx), ty(gy), tx(gx + gw), ty(gy + gh)]
        sd.rounded_rectangle(box, radius=8, fill=col, outline=border, width=2)
        gld.rounded_rectangle(box, radius=8, outline=hex_to_rgba(g.get("color", "#2b4a78"), 160), width=5)

    # Subtle signal wires
    for _, src, _, dst, _, _ in links:
        sn = node_by_id[src]
        dn = node_by_id[dst]
        x1 = tx(sn["pos"][0] + sn["size"][0])
        y1 = ty(sn["pos"][1] + sn["size"][1] * 0.45)
        x2 = tx(dn["pos"][0])
        y2 = ty(dn["pos"][1] + dn["size"][1] * 0.45)
        sd.line([(x1, y1), (x2, y2)], fill=hex_to_rgba(sn.get("color", "#4aa3df"), 28), width=1)

    # All 707 vivid rainbow tiles + glow
    for n in nodes:
        x, y = n["pos"]
        w, h = n["size"]
        bg = hex_to_rgba(n.get("bgcolor", "#182640"), 245)
        hd = hex_to_rgba(n.get("color", "#2b4a78"), 255)
        x1, y1 = tx(x), ty(y - 24)
        x2, y2 = tx(x + w), ty(y + h)
        y_hdr = ty(y + 18)
        sd.rounded_rectangle([x1, y1, x2, y2], radius=3, fill=bg, outline=hd, width=1)
        sd.rectangle([x1, y1, x2, min(y_hdr, y2)], fill=hd)
        gld.rectangle([x1, y1, x2, y2], fill=hex_to_rgba(n.get("color", "#2b4a78"), 95))

    glow_blurred = glow_layer.filter(ImageFilter.GaussianBlur(radius=14))
    comp = Image.alpha_composite(bg_img, grid_layer)
    comp = Image.alpha_composite(comp, glow_blurred)
    comp = Image.alpha_composite(comp, sharp_layer).convert("RGB")
    comp.save(OUT_BANNER, "JPEG", quality=93, optimize=True)
    print(f"[WROTE] {OUT_BANNER} ({OUT_BANNER.stat().st_size:,} bytes, {W}x{H})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
