#!/usr/bin/env python3
"""
Render a high-resolution visual architectural preview of all 707 color-coded cards,
20 console groups, and 1,458 links from example_workflows/signal_707_broadcast_console.json
into example_workflows/signal_707_broadcast_console.webp (for ComfyUI's Template Browser).
"""
from __future__ import annotations

import json
from pathlib import Path
from PIL import Image, ImageDraw

REPO_ROOT = Path(__file__).resolve().parent.parent
WF_PATH = REPO_ROOT / "example_workflows" / "signal_707_broadcast_console.json"
OUT_WEBP = REPO_ROOT / "example_workflows" / "signal_707_broadcast_console.webp"


def hex_to_rgba(h: str, alpha: int = 255) -> tuple[int, int, int, int]:
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(ch * 2 for ch in h)
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), alpha)


def main() -> int:
    wf = json.loads(WF_PATH.read_text(encoding="utf-8"))
    nodes = wf["nodes"]
    links = wf["links"]
    groups = wf["groups"]
    node_by_id = {n["id"]: n for n in nodes}

    # Compute world bounds
    min_x = min(g["bounding"][0] for g in groups) - 160
    min_y = min(g["bounding"][1] for g in groups) - 160
    max_x = max(g["bounding"][0] + g["bounding"][2] for g in groups) + 160
    max_y = max(g["bounding"][1] + g["bounding"][3] for g in groups) + 160

    W, H = 1920, 1080
    sx = (W - 80) / (max_x - min_x)
    sy = (H - 80) / (max_y - min_y)
    scale = min(sx, sy)
    ox = (W - (max_x - min_x) * scale) / 2.0 - min_x * scale
    oy = (H - (max_y - min_y) * scale) / 2.0 - min_y * scale

    def tx(x: float) -> float:
        return x * scale + ox

    def ty(y: float) -> float:
        return y * scale + oy

    img = Image.new("RGBA", (W, H), (10, 13, 20, 255))
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)

    # Subtle studio grid
    for gx in range(0, W, 32):
        od.line([(gx, 0), (gx, H)], fill=(255, 255, 255, 8), width=1)
    for gy in range(0, H, 32):
        od.line([(0, gy), (W, gy)], fill=(255, 255, 255, 8), width=1)

    # Draw groups first
    for g in groups:
        gx, gy, gw, gh = g["bounding"]
        col = hex_to_rgba(g.get("color", "#2b4a78"), 38)
        border = hex_to_rgba(g.get("color", "#2b4a78"), 140)
        od.rounded_rectangle(
            [tx(gx), ty(gy), tx(gx + gw), ty(gy + gh)],
            radius=6,
            fill=col,
            outline=border,
            width=2,
        )

    # Draw subtle signal wires behind cards so COMFY typography pops cleanly
    for _, src, _, dst, _, _ in links:
        sn = node_by_id[src]
        dn = node_by_id[dst]
        sh = 30 if sn.get("flags", {}).get("collapsed") else sn["size"][1]
        dh = 30 if dn.get("flags", {}).get("collapsed") else dn["size"][1]
        x1 = tx(sn["pos"][0] + sn["size"][0])
        y1 = ty(sn["pos"][1] + sh * 0.4)
        x2 = tx(dn["pos"][0])
        y2 = ty(dn["pos"][1] + dh * 0.4)
        lcol = hex_to_rgba(sn.get("color", "#4aa3df"), 24)
        od.line([(x1, y1), (x2, y2)], fill=lcol, width=1)

    # Draw all 707 colored node cards
    for n in nodes:
        x, y = n["pos"]
        w, h = n["size"]
        eff_h = 34 if n.get("flags", {}).get("collapsed") else h
        bg = hex_to_rgba(n.get("bgcolor", "#182640"), 245)
        hd = hex_to_rgba(n.get("color", "#2b4a78"), 255)
        x1, y1 = tx(x), ty(y - 24)
        x2, y2 = tx(x + w), ty(y + eff_h)
        y_hdr = ty(y + 18)
        od.rounded_rectangle([x1, y1, x2, y2], radius=3, fill=bg, outline=hd, width=1)
        od.rectangle([x1, y1, x2, min(y_hdr, y2)], fill=hd)

    final = Image.alpha_composite(img, overlay).convert("RGB")
    final.save(OUT_WEBP, "WEBP", quality=92, method=6)
    print(f"[WROTE] {OUT_WEBP} ({OUT_WEBP.stat().st_size:,} bytes, {W}x{H})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
