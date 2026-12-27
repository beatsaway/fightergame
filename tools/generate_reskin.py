"""Generate original reskin assets for the faithful OpenLF2 mod.

Only source geometry (resource names, bitmap dimensions, sprite-sheet grids,
frame state names and body-box sizes) is read from the installer. Every pixel
and audio sample written by this script is generated here; no source image or
sound is copied.
"""
from __future__ import annotations

import hashlib
import io
import math
import random
import re
import struct
import subprocess
import sys
import wave
from collections import defaultdict
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lf2_archive import Lf2Archive, bmp_size, decode_character_record, dib_size, pe_bitmap_resources
from compact_assets import compact_tree

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT.parent
INSTALLER = WORKSPACE / "OpenLF2-main" / "LF2_v2.0a.exe"
PRISM_DIR = WORKSPACE / "prism-riot"
MOD_DIR = ROOT / "mods" / "prism-reskin"
ASSET_DIR = MOD_DIR / "assets"
RES_DIR = ASSET_DIR / "res"
PE_DIR = ASSET_DIR / "pe"
MOD_RESOURCE = "mods/prism-reskin/assets/"

BLACK = (0, 0, 0)


def hex_rgb(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


def mix(a, b, t):
    return tuple(round(a[i] * (1 - t) + b[i] * t) for i in range(3))


def shade(c, amount):
    return tuple(max(1, min(255, c[i] + amount)) for i in range(3))


def save_bmp(img: Image.Image, path: Path, opaque_black=True) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if img.mode != "RGB":
        if opaque_black:
            bg = Image.new("RGBA", img.size, (0, 0, 0, 255))
            img = Image.alpha_composite(bg, img.convert("RGBA"))
        img = img.convert("RGB")
    img.save(path, "BMP")


def load_roster():
    text = (PRISM_DIR / "js" / "roster.js").read_text(encoding="utf-8")
    parts = re.split(r"\n\s*\{\n\s*id:\s*\"", text)[1:]
    roster = {}
    for part in parts:
        fid = part.split("\"", 1)[0]
        ref = re.search(r"ref:\s*\"(\w+)\"", part).group(1)
        name = re.search(r"name:\s*\"([^\"]+)\"", part).group(1)
        colors_block = re.search(r"colors:\s*\{([^}]+)\}", part).group(1)
        colors = {k: hex_rgb(v) for k, v in re.findall(r"(\w+):\s*\"(#[0-9a-fA-F]{6})\"", colors_block)}
        build = float(re.search(r"build:\s*([\d.]+)", part).group(1))
        height = float(re.search(r"height:\s*([\d.]+)", part).group(1))
        headgear = re.search(r"headgear:\s*\"(\w+)\"", part).group(1)
        weapon = re.search(r"weapon:\s*\"(\w+)\"", part).group(1)
        roster[ref] = {"id": fid, "ref": ref, "name": name, "colors": colors, "build": build,
                       "height": height, "headgear": headgear, "weapon": weapon}
    return roster


def classify_pose(name: str) -> str:
    n = name.lower()
    if n in ("standing", "early_standing"):
        return "idle"
    if "stand" in n or "crouch" in n or "tired" in n or n in ("dummy", "stop_running", "stop_run"):
        return "idle"
    if "walk" in n:
        return "walk"
    if "run" in n or n == "dash":
        return "run"
    if n == "jump":
        return "air"
    if "defend" in n and "attack" not in n:
        return "guard"
    if "attack" in n or "punch" in n or "sword" in n or n in ("super", "run"):
        return "heavy" if any(w in n for w in ("super", "attack", "sword", "run", "singlong")) else "light"
    if n in ("injured", "broken_defend"):
        return "hurt"
    if "fall" in n or "lying" in n or "caught" in n:
        return "down"
    if n == "ice":
        return "frozen"
    if n == "fire":
        return "burn"
    if n.startswith("walking") or n.startswith("running") or "row" in n or "throw" in n or "pick" in n:
        return "walk"
    return "special"


POSE_PRIORITY = {"special": 9, "heavy": 8, "light": 7, "guard": 6, "hurt": 5, "down": 4,
                 "frozen": 4, "burn": 4, "run": 3, "walk": 2, "air": 2, "idle": 1}


def parse_record(a: Lf2Archive, name: str):
    raw = a.read("data/" + name + ".dat")
    text = decode_character_record(raw)
    header = text[text.index("<bmp_begin>"):text.index("<bmp_end>")]
    sheets = []
    for m in re.finditer(r"file\((\d+)-(\d+)\):\s*(\S+)\s+w:\s*(\d+)\s+h:\s*(\d+)\s+row:\s*(\d+)\s+col:\s*(\d+)", header):
        first, last, path, cw, ch, rows, cols = m.groups()
        sheets.append({"first": int(first), "last": int(last), "path": path.replace("\\", "/").lower(),
                       "cw": int(cw), "ch": int(ch), "rows": int(rows), "cols": int(cols)})
    frames = []
    for m in re.finditer(r"<frame>\s*(\d+)\s*(\S+)\s*\n(.*?)<frame_end>", text, re.S):
        fid, state, body = int(m.group(1)), m.group(2), m.group(3)
        pic = re.search(r"\bpic:\s*(\d+)", body)
        cx = re.search(r"\bcenterx:\s*(-?\d+)", body)
        cy = re.search(r"\bcentery:\s*(-?\d+)", body)
        bdy = re.search(r"\bbdy:\s*(.*?)bdy_end:", body, re.S)
        bw = bh = None
        if bdy:
            vals = {k: int(v) for k, v in re.findall(r"(\w+):\s*(-?\d+)", bdy.group(1))}
            bw, bh = vals.get("w"), vals.get("h")
        if pic:
            frames.append({"id": fid, "state": state, "pose": classify_pose(state),
                           "pic": int(pic.group(1)), "cx": int(cx.group(1)) if cx else None,
                           "cy": int(cy.group(1)) if cy else None, "bw": bw, "bh": bh})
    name_m = re.search(r"\bname:\s*(\S+)", header)
    head_m = re.search(r"\bhead:\s*(\S+)", header)
    small_m = re.search(r"\bsmall:\s*(\S+)", header)
    return {"text": text, "sheets": sheets, "frames": frames,
            "name": name_m.group(1).replace("_", " ") if name_m else name,
            "head": head_m.group(1).replace("\\", "/").lower() if head_m else None,
            "small": small_m.group(1).replace("\\", "/").lower() if small_m else None}


def best_pictures(frames):
    result = {}
    for fr in frames:
        prev = result.get(fr["pic"])
        if prev is None or POSE_PRIORITY[fr["pose"]] >= POSE_PRIORITY[prev["pose"]]:
            result[fr["pic"]] = fr
    return result


def dominant_body(frames, sheet):
    for want in ("idle", "walk", "guard", "special"):
        opts = [f for f in frames if f["pose"] == want and f["bw"] and f["bh"]]
        if opts:
            opts.sort(key=lambda f: (abs((f["bh"] or 0) - sheet["ch"] * 0.74), f["id"]))
            return opts[0]["bw"], opts[0]["bh"]
    return max(20, int(sheet["cw"] * 0.5)), max(28, int(sheet["ch"] * 0.68))


# ---------------------------------------------------------------------------
# Pixel-art character renderer
# ---------------------------------------------------------------------------

def draw_character_cell(w, h, info, pose="idle", cx=None, cy=None, body_w=40, body_h=60, phase=0.0):
    S = 3
    W, H = w * S, h * S
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = info["colors"]
    primary, secondary, light, dark, accent, aura = c["primary"], c["secondary"], c["light"], c["dark"], c["accent"], c["aura"]
    outline = mix(dark, (4, 5, 18), 0.35)
    cx = cx if cx is not None else w // 2
    cy = cy if cy is not None else h - 1
    body_h = min(max(24, body_h), max(28, cy - 1))
    body_w = min(max(18, body_w), max(24, w - 4))
    sc = body_h / 64.0
    X = (cx + 0.5) * S
    F = (cy + 0.5) * S
    Y = lambda v: F - v * sc * S
    P = lambda v: X + v * sc * S

    def line(points, fill, width):
        pts = [(px, py) for px, py in points]
        d.line(pts, fill=fill, width=max(1, int(round(width * S))), joint="curve")
        r = max(1, int(round(width * S / 2)))
        for px, py in pts:
            d.ellipse((px - r, py - r, px + r, py + r), fill=fill)

    def poly(points, fill, outline_col=None, width=1):
        d.polygon(points, fill=fill)
        if outline_col:
            d.line(points + [points[0]], fill=outline_col, width=max(1, int(width * S)))

    def ellipse(cx_, cy_, rx, ry, fill, outline_col=None, width=1):
        d.ellipse((cx_ - rx, cy_ - ry, cx_ + rx, cy_ + ry), fill=fill, outline=outline_col, width=max(1, int(width * S)))

    # Pose variables in design units where feet=0, body height~64.
    stride = 0
    lift = 0
    lean = 0
    crouch = 0
    arm_front = 7
    arm_back = 7
    shield = False
    glow = False
    down = False
    if pose == "walk":
        stride = 4
        arm_front = 9
        arm_back = 4
    elif pose == "run":
        stride = 7
        lean = 3
        arm_front = 12
        arm_back = 1
    elif pose == "air":
        lift = 10
        arm_front = 10
        arm_back = 3
        crouch = 3
    elif pose == "guard":
        stride = 3
        crouch = 3
        arm_front = 2
        arm_back = 3
        shield = True
    elif pose in ("light", "heavy", "special"):
        stride = 3
        lean = 2 if pose == "light" else 4
        arm_front = 12 if pose == "light" else 17
        arm_back = 2
        glow = True
    elif pose == "hurt":
        lean = -4
        arm_front = 3
        arm_back = 2
        stride = 2
    elif pose == "down":
        down = True
    elif pose == "frozen":
        arm_front = 4
        arm_back = 4
    elif pose == "burn":
        lean = -3
        arm_front = 9
        arm_back = 3
    phase = phase * math.tau
    if not down:
        hip_y = 27 - crouch
        shoulder_y = 48 - crouch
        head_y = 56 - crouch
        # cape behind
        cape = [(P(-4), Y(shoulder_y + 2)), (P(-16), Y(hip_y - 2 + math.sin(phase) * 2)),
                (P(-11), Y(7)), (P(-3), Y(13)), (P(2), Y(shoulder_y - 5))]
        poly(cape, mix(secondary, dark, 0.25), outline, 0.8)
        # legs
        for side, color in ((-1, mix(primary, dark, 0.48)), (1, primary)):
            fx = side * 4 + (stride * (1 if side > 0 else -1))
            fy = 1 + (lift if pose == "air" and side > 0 else 0)
            lx = P(side * 4)
            ty = Y(hip_y)
            px = P(fx + lean * 0.3)
            py = Y(fy)
            line([(lx, ty), (px, py)], outline, 7.4)
            line([(lx, ty), (px, py)], color, 5.2)
            ellipse(px, py, 3.0 * S, 1.8 * S, accent if info["weapon"] == "greaves" else mix(secondary, dark, 0.2))
        # back arm
        line([(P(-6), Y(shoulder_y)), (P(-10 - arm_back * 0.3 + lean), Y(hip_y - arm_back))], outline, 6.8)
        line([(P(-6), Y(shoulder_y)), (P(-10 - arm_back * 0.3 + lean), Y(hip_y - arm_back))], mix(primary, dark, 0.54), 4.7)
        # torso
        torso = [(P(-8 + lean), Y(shoulder_y + 2)), (P(9 + lean), Y(shoulder_y + 2)),
                 (P(7 + lean * 0.4), Y(hip_y - 1)), (P(-7 + lean * 0.4), Y(hip_y - 1))]
        poly(torso, primary, outline, 0.9)
        poly([(P(-7 + lean), Y(shoulder_y + 1)), (P(-1 + lean), Y(shoulder_y - 4)),
              (P(-2), Y(hip_y - 1)), (P(-7), Y(hip_y - 1))], mix(primary, secondary, 0.3))
        d.line([(P(-6), Y(hip_y - 1)), (P(6), Y(hip_y - 1))], fill=accent, width=max(1, int(1.6 * S)))
        # chest reactor
        ellipse(P(1 + lean * 0.6), Y(shoulder_y - 8), 2.8 * S, 2.8 * S, accent)
        ellipse(P(1 + lean * 0.6), Y(shoulder_y - 8), 1.1 * S, 1.1 * S, light)
        # front arm
        hy = hip_y - arm_front
        hx = 7 + arm_front + lean
        line([(P(7 + lean), Y(shoulder_y)), (P(hx), Y(hy))], outline, 7.0)
        line([(P(7 + lean), Y(shoulder_y)), (P(hx), Y(hy))], primary, 4.9)
        ellipse(P(7 + lean), Y(shoulder_y), 4.2 * S, 4.2 * S, secondary, outline, 0.8)
        # head
        hr = 7.6
        ellipse(P(lean + 1), Y(head_y), hr * S, hr * S, mix(primary, dark, 0.35), outline, 1.0)
        # visor
        d.rectangle([P(lean + 1), Y(head_y + 2), P(lean + 7), Y(head_y - 2)], fill=accent)
        d.line([(P(lean + 2), Y(head_y + 2)), (P(lean + 7), Y(head_y + 2))], fill=light, width=max(1, int(0.7 * S)))
        # headgear
        draw_headgear(d, info["headgear"], P(lean + 1), Y(head_y), hr * sc * S, sc, primary, secondary, light, dark, accent, aura, outline, S)
        # weapon/gauntlets
        draw_weapon(d, info["weapon"], P(hx), Y(hy), sc, primary, secondary, light, dark, accent, aura, outline, S, pose)
        if shield:
            d.arc((P(2), Y(shoulder_y + 16), P(25), Y(hip_y - 18)), start=-65, end=65, fill=outline, width=int(3.4 * S))
            d.arc((P(2), Y(shoulder_y + 16), P(25), Y(hip_y - 18)), start=-60, end=60, fill=aura, width=int(1.8 * S))
        if glow:
            for i in range(4):
                rr = (5 + i * 4) * S * sc
                gx = P(hx + 1.5) + (i % 2) * rr * 0.7
                gy = Y(hy + 1) - (i % 2) * rr * 0.5
                d.ellipse((gx - rr, gy - rr, gx + rr, gy + rr), outline=None, fill=aura)
    else:
        # Downed: a compact original silhouette on the floor.
        hip_x = 0
        for i, (col, yy) in enumerate(((mix(primary, dark, 0.45), 3), (primary, 6))):
            d.rounded_rectangle((P(-18), Y(yy + 15), P(13), Y(yy + 2)), radius=int(3 * S), fill=outline)
            d.rounded_rectangle((P(-17), Y(yy + 14), P(12), Y(yy + 3)), radius=int(2.5 * S), fill=col)
        ellipse(P(16), Y(8), 6.5 * S * sc, 6.5 * S * sc, mix(primary, dark, 0.35), outline, 0.9)
        d.rectangle([P(14), Y(10), P(21), Y(6)], fill=accent)
        ellipse(P(-20), Y(5), 3 * S * sc, 2 * S * sc, accent)
    if pose == "frozen":
        overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        od = ImageDraw.Draw(overlay)
        for ox, oy, rr in ((-8, 26, 6), (4, 15, 7), (-2, 39, 5)):
            points = [(P(ox), Y(oy + rr)), (P(ox + rr * .8), Y(oy)), (P(ox), Y(oy - rr)), (P(ox - rr * .8), Y(oy))]
            od.polygon(points, fill=(157, 240, 255, 170))
        img = Image.alpha_composite(img, overlay)
        d = ImageDraw.Draw(img)
    if pose == "burn":
        for i, col in enumerate((accent, aura, secondary)):
            x0 = P(-12 + i * 6)
            d.polygon([(x0, Y(45)), (x0 + 4 * S * sc, Y(55)), (x0 + 9 * S * sc, Y(44)), (x0 + 5 * S * sc, Y(36))],
                      fill=col + (190,))
    out = img.resize((w, h), Image.Resampling.LANCZOS)
    # Pure black is the sprite colour key; composite edges are safe because this runs only on RGBA.
    result = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    result.alpha_composite(out)
    return result


def draw_headgear(d, gear, x, y, r, sc, primary, secondary, light, dark, accent, aura, outline, S):
    w = max(1, int(1.8 * S))
    def tri(points, fill, oc=outline):
        d.polygon(points, fill=fill, outline=oc)
    if gear == "halo":
        d.ellipse((x - r * 1.5, y - r * 2.25, x + r * 1.5, y - r * 0.95), outline=accent, width=w)
    elif gear == "flame":
        for i in range(-2, 3):
            bx = x + i * r * 0.46
            tri([(bx - r * 0.3, y - r * 0.65), (bx + r * 0.12, y - r * (1.25 + 0.18 * (i % 2))), (bx + r * 0.35, y - r * 0.65)], accent if i % 2 else aura)
    elif gear == "icecrown":
        for i in range(-2, 3):
            bx = x + i * r * 0.42
            hh = r * (1.25 if i == 0 else 0.9 if abs(i) == 1 else 0.6)
            tri([(bx - r * 0.25, y - r * 0.65), (bx, y - r * 0.65 - hh), (bx + r * 0.25, y - r * 0.65)], light, secondary)
    elif gear == "horns":
        for side in (-1, 1):
            tri([(x + side * r * 0.5, y - r * 0.5), (x + side * r * 1.65, y - r * 1.8), (x + side * r * 0.95, y - r * 0.8)], secondary)
    elif gear == "crown":
        tri([(x - r, y - r * 0.62), (x - r * 1.12, y - r * 1.7), (x - r * 0.35, y - r * 1.15), (x, y - r * 2.2),
             (x + r * 0.35, y - r * 1.15), (x + r * 1.12, y - r * 1.7), (x + r, y - r * 0.62)], accent)
        d.ellipse((x - r * 0.2, y - r * 1.5, x + r * 0.2, y - r * 1.1), fill=primary)
    elif gear in ("hat", "widehat"):
        d.ellipse((x - r * 1.7, y - r * 1.1, x + r * 1.7, y - r * 0.6), fill=dark, outline=secondary, width=max(1, S))
        tri([(x - r, y - r), (x + (r * 0.6 if gear == "widehat" else 0), y - r * (2.7 if gear == "widehat" else 2.0)), (x + r, y - r)], dark, secondary)
    elif gear == "mohawk":
        for i in range(-2, 3):
            bx = x + i * r * 0.35
            tri([(bx - r * 0.24, y - r * 0.7), (bx + r * (0.12 if i < 0 else -0.1), y - r * 1.6), (bx + r * 0.26, y - r * 0.7)], secondary)
    elif gear == "hood":
        d.arc((x - r * 1.25, y - r * 1.5, x + r * 1.25, y + r * 0.95), start=155, end=335, fill=outline, width=int(3.3 * S))
        d.arc((x - r * 1.1, y - r * 1.35, x + r * 1.25, y + r * 0.7), start=165, end=320, fill=primary, width=int(1.6 * S))
    elif gear == "mohawk-ish":
        pass
    elif gear in ("helm", "wingedhelm"):
        d.arc((x - r * 1.05, y - r * 1.33, x + r * 1.05, y + r * 0.25), start=180, end=360, fill=primary, width=int(2.7 * S))
        d.line([(x, y - r * 1.48), (x, y - r * 0.55)], fill=accent, width=max(1, S))
        if gear == "wingedhelm":
            for side in (-1, 1):
                tri([(x + side * r * 0.85, y - r * 0.55), (x + side * r * 2.25, y - r * 1.95), (x + side * r * 1.35, y - r * 0.5)], secondary)
    elif gear == "topknot":
        d.ellipse((x - r * 0.5, y - r * 1.9, x + r * 0.5, y - r * 1.0), fill=dark, outline=secondary, width=max(1, S))
        d.line([(x - r, y - r * 1.25), (x + r * 1.4, y - r * 1.45)], fill=accent, width=max(1, S))
    elif gear == "antenna":
        d.line([(x, y - r * 1.15), (x + r * 0.35, y - r * 2.1), (x + r * 1.25, y - r * 2.0)], fill=secondary, width=w)
        d.ellipse((x + r * 1.05, y - r * 2.25, x + r * 1.55, y - r * 1.75), fill=accent)
    elif gear == "twincrest":
        tri([(x - r * 0.75, y - r * 0.65), (x - r * 1.05, y - r * 1.9), (x - r * 0.15, y - r * 1.15)], secondary)
        tri([(x - r * 0.1, y - r * 1.05), (x + r * 0.55, y - r * 2.0), (x + r * 1.05, y - r * 1.1), (x + r * 0.15, y - r * 0.7)], primary)
    elif gear == "crest":
        tri([(x - r * 0.55, y - r * 0.8), (x - r * 0.12, y - r * 2.0), (x + r * 0.25, y - r * 1.95), (x + r * 0.65, y - r * 0.85)], secondary)
    elif gear == "feather":
        tri([(x - r * 0.45, y - r * 0.95), (x - r * 2.05, y - r * 1.9), (x - r * 1.95, y - r * 0.6), (x - r * 0.65, y - r * 0.1)], secondary)
        tri([(x - r * 1.65, y - r * 1.45), (x - r * 0.9, y - r * 0.65), (x - r * 1.8, y - r * 0.68)], light)
    elif gear == "fin":
        for side in (-1, 1):
            tri([(x + side * r * 0.5, y - r * 0.5), (x + side * r * 2.0, y - r * 1.3), (x + side * r * 1.45, y - r * 0.15)], secondary)
    elif gear == "band":
        d.line([(x - r, y - r * 0.3), (x + r, y - r * 0.3)], fill=secondary, width=int(2.2 * S))
        d.line([(x - r * 0.9, y - r * 0.35), (x - r * 2.8, y - r * 0.8), (x - r * 2.5, y - r * 0.2)], fill=secondary, width=int(1.2 * S))
    elif gear == "visor":
        d.rectangle((x - r * 0.05, y - r * 0.45, x + r * 0.95, y - r * 0.05), fill=primary, outline=outline)
        d.rectangle((x - r * 1.25, y - r * 0.45, x - r * 0.85, y + r * 0.25), fill=secondary, outline=outline)
    elif gear == "bandana":
        d.line([(x - r, y - r * 0.3), (x + r, y - r * 0.3)], fill=secondary, width=int(2.2 * S))
        d.polygon([(x - r * 0.9, y - r * 0.45), (x - r * 2.6, y - r * 0.8), (x - r * 2.1, y - r * 0.15), (x - r * 0.9, y + r * 0.05)], fill=primary)
    elif gear == "ribbon":
        d.arc((x - r * 1.25, y - r * 1.2, x + r * 0.8, y + r * 0.1), start=155, end=305, fill=secondary, width=int(2.1 * S))
        d.line([(x - r * 0.8, y - r * 0.9), (x - r * 2.6, y - r * 1.2), (x - r * 3.3, y - r * 0.35)], fill=secondary, width=int(1.7 * S))
    elif gear == "batwings":
        for side in (-1, 1):
            pts = [(x + side * r * 0.4, y - r * 0.5), (x + side * r * 2.15, y - r * 1.75),
                   (x + side * r * 1.55, y - r * 1.4), (x + side * r * 1.85, y - r * 0.8),
                   (x + side * r * 1.1, y - r * 0.85), (x + side * r * 0.8, y + r * 0.1)]
            tri(pts, dark, secondary)
    else:
        d.line([(x - r * 0.55, y - r * 0.7), (x, y - r * 1.35), (x + r * 0.6, y - r * 0.65)], fill=secondary, width=max(1, S))


def draw_weapon(d, weapon, x, y, sc, primary, secondary, light, dark, accent, aura, outline, S, pose):
    w = max(1, int(2.2 * S * sc))
    def L(x1, y1, x2, y2, col, ww=w):
        d.line([(x, y + y1), (x + x2, y + y2)], fill=col, width=ww)
    def T(pts, fill, oc=outline):
        d.polygon([(x + a, y + b) for a, b in pts], fill=fill, outline=oc)
    U = sc * S
    if weapon in ("trident", "shieldlance", "lightspear"):
        L(-1 * U, -4 * U, 15 * U, 17 * U, secondary, max(2, w))
        if weapon == "trident":
            for off in (-3, 0, 3):
                L(13 * U, (15 + off) * U, 19 * U, (23 + off) * U, accent, max(1, w - 1))
        else:
            T([(15 * U, 15 * U), (25 * U, 26 * U), (15 * U, 24 * U), (11 * U, 20 * U)], light)
            if weapon == "lightspear":
                L(8 * U, 9 * U, 10 * U, 5 * U, accent, max(1, w - 1))
                L(10 * U, 12 * U, 14 * U, 7 * U, accent, max(1, w - 1))
        if weapon == "shieldlance":
            d.ellipse((x - 8 * U, y - 7 * U, x + 2 * U, y + 5 * U), fill=secondary, outline=accent, width=max(1, S))
    elif weapon in ("staff", "crystalstaff"):
        L(0, 0, 10 * U, 24 * U, secondary, max(2, w))
        r = (4.2 if weapon == "crystalstaff" else 3.2) * U
        tx, ty = x + 10 * U, y - 24 * U
        d.ellipse((tx - r, ty - r, tx + r, ty + r), fill=primary, outline=light, width=max(1, S))
    elif weapon == "bow":
        d.arc((x - 3 * U, y - 18 * U, x + 11 * U, y + 8 * U), start=285, end=75, fill=secondary, width=max(2, w))
        L(3 * U, 5 * U, 3 * U, 15 * U, light, max(1, S))
    elif weapon == "crossbow":
        L(0, 2 * U, 13 * U, 3 * U, secondary, max(2, w))
        d.arc((x + 3 * U, y - 6 * U, x + 15 * U, y + 9 * U), start=285, end=75, fill=accent, width=max(2, w))
    elif weapon == "twinblades":
        for side in (-1, 1):
            L(0, 2 * U * side, 15 * U, (16 * side - 1) * U, light, max(2, w))
            L(2 * U, 3 * U * side, 12 * U, (11 * side) * U, accent, max(1, w - 2))
    elif weapon == "claws":
        for off in (-4, 0, 4):
            L(1 * U, off * U, 11 * U, (off * 1.5 - 1) * U, accent, max(1, w - 1))
    elif weapon == "hammer":
        L(0, 0, 13 * U, 18 * U, secondary, max(2, w))
        T([(9 * U, 13 * U), (18 * U, 12 * U), (22 * U, 20 * U), (12 * U, 23 * U)], secondary)
        T([(13 * U, 16 * U), (17 * U, 15 * U), (19 * U, 19 * U), (15 * U, 20 * U)], accent)
    elif weapon == "cleaver":
        L(-1 * U, 1 * U, 8 * U, 11 * U, secondary, max(2, w))
        T([(6 * U, 8 * U), (21 * U, 13 * U), (18 * U, 25 * U), (11 * U, 24 * U), (10 * U, 18 * U), (4 * U, 15 * U)], primary, light)
    elif weapon in ("greatsword", "fanblade"):
        L(0, 0, 23 * U, 23 * U, light, max(3, w + 1))
        L(2 * U, -2 * U, 23 * U, 19 * U, accent, max(1, w - 2))
        d.line([(x - 2 * U, y - 1 * U), (x + 4 * U, y - 5 * U)], fill=secondary, width=max(2, w))
        if weapon == "fanblade":
            T([(2 * U, 2 * U), (17 * U, 3 * U), (13 * U, 17 * U)], primary, light)
    elif weapon == "pipe":
        L(0, 0, 15 * U, 18 * U, secondary, max(2, w))
        d.ellipse((x + 12 * U, y - 21 * U, x + 18 * U, y - 15 * U), fill=primary)
    elif weapon in ("orb", "voidorb"):
        r = (6 if weapon == "voidorb" else 4.3) * U
        tx, ty = x + 5 * U, y - 4 * U
        d.ellipse((tx - r, ty - r, tx + r, ty + r), fill=primary, outline=light, width=max(1, S))
        d.ellipse((tx - r * 1.6, ty - r * 0.35, tx + r * 1.6, ty + r * 0.35), outline=secondary, width=max(1, S))
    elif weapon == "beads":
        for i in range(6):
            tx = x + (2 + i * 2.1) * U
            ty = y + math.sin(i * 1.4) * 2 * U
            rr = 1.6 * U
            d.ellipse((tx - rr, ty - rr, tx + rr, ty + rr), fill=secondary if i % 2 else accent)
    elif weapon in ("gauntlets", "bracers"):
        r = (4.0 if weapon == "gauntlets" else 3.1) * U
        d.ellipse((x - r, y - r, x + r, y + r), fill=primary, outline=light, width=max(1, S))
    elif weapon == "dualhalo":
        d.ellipse((x - 7 * U, y - 13 * U, x + 1 * U, y + 5 * U), outline=secondary, width=max(2, w - 1))
        d.ellipse((x + 2 * U, y - 14 * U, x + 9 * U, y + 4 * U), outline=primary, width=max(2, w - 1))
    elif weapon == "greaves":
        pass


def generate_character_sheets(a: Lf2Archive, roster):
    sheet_meta = {}
    for ref in roster:
        rec = parse_record(a, ref)
        pics = best_pictures(rec["frames"])
        info = roster[ref]
        # Add image size and grid metadata for every declared sheet.
        for index, sheet in enumerate(rec["sheets"]):
            try:
                w, h, _, _ = bmp_size(a.read(sheet["path"]))
            except Exception:
                try:
                    w, h, _, _ = bmp_size(a.read(sheet["path"].replace("data/", "")))
                except Exception:
                    continue
            sheet["w"], sheet["h"] = w, h
            sheet["ref"] = ref
            sheet["char_name"] = rec["name"]
            sheet["info"] = info
            sheet["pics"] = pics
            sheet["body_w"], sheet["body_h"] = dominant_body(rec["frames"], sheet)
            sheet_meta[sheet["path"]] = sheet
    for sheet in sheet_meta.values():
        w, h = sheet["w"], sheet["h"]
        cw, ch, cols, rows, first = sheet["cw"], sheet["ch"], sheet["cols"], sheet["rows"], sheet["first"]
        img = Image.new("RGB", (w, h), BLACK)
        base = create_cell_grid(sheet, first)
        img.paste(base, (0, 0))
        # The "_b" sheets reuse the same art family; our generated blueprints give them a fresh tint.
        if "_b" in Path(sheet["path"]).stem:
            tint = Image.new("RGB", (w, h), (9, 12, 42))
            img = Image.blend(img, tint, 0.16)
        save_bmp(img, RES_DIR / sheet["path"])


def create_cell_grid(sheet, offset_first=None):
    w, h = sheet["w"], sheet["h"]
    cw, ch, cols, rows, first = sheet["cw"], sheet["ch"], sheet["cols"], sheet["rows"], (offset_first if offset_first is not None else sheet["first"])
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    info = sheet["info"]
    pics = sheet["pics"]
    for row in range(rows):
        for col in range(cols):
            pic = first + row * cols + col
            fr = pics.get(pic)
            if fr:
                pose, cx, cy = fr["pose"], fr["cx"], fr["cy"]
            else:
                # Unreferenced cells: use an idle picture from the same relative sheet position when it exists.
                fallback_pic = (first - sheet["first"]) + row * cols + col
                fr = pics.get(fallback_pic)
                pose, cx, cy = (fr["pose"], fr["cx"], fr["cy"]) if fr else ("idle", None, None)
            cell = draw_character_cell(cw, ch, info, pose, cx, cy, sheet["body_w"], sheet["body_h"], row + col * 0.13)
            x0, y0 = col * (cw + 1), row * (ch + 1)
            img.alpha_composite(cell, (x0, y0))
    return img


def generate_energy_sheet(a, path, w, h, meta=None, palette=None, style=None):
    img = Image.new("RGB", (w, h), BLACK)
    d = ImageDraw.Draw(img)
    seed = int(hashlib.sha1(path.encode()).hexdigest()[:8], 16)
    rng = random.Random(seed)
    if palette is None:
        # Character-themed energy palette when possible.
        base = None
        for ref, info in roster.items():
            if ref in path:
                base = info
                break
        if base:
            c = base["colors"]
            palette = [c["primary"], c["secondary"], c["light"], c["accent"], c["aura"]]
        else:
            hue = rng.randrange(360)
            palette = [hsl(hue, 0.8, 0.58), hsl((hue + 55) % 360, 0.86, 0.7), (245, 245, 255), hsl((hue + 160) % 360, 0.8, 0.62)]
    style = style or ("bat" if "bat" in path else "arrow" if "arrow" in path else "wind" if "wind" in path else
                      "flame" if "flame" in path or "firen" in path else "ice" if "freeze" in path else
                      "weapon" if "weapon" in path else "burst")
    if meta:
        cw, ch, cols, rows, first = meta["cw"], meta["ch"], meta["cols"], meta["rows"], meta["first"]
        cells = [(col * (cw + 1), row * (ch + 1), cw, ch, row * cols + col + first)
                 for row in range(rows) for col in range(cols)]
    else:
        # Unknown grid: paint a procedural repeating motif at the native canvas dimensions.
        cells = [(0, 0, w, h, 0)]
    for x0, y0, cw, ch, index in cells:
        if x0 + cw > w or y0 + ch > h:
            continue
        phase = (index / max(1, len(cells)))
        if style == "weapon":
            draw_item_icon(d, x0, y0, cw, ch, path, palette, rng)
        elif style == "arrow":
            cx, cy = x0 + cw // 2, y0 + ch // 2
            d.polygon([(x0 + cw - 5, cy), (cx, cy - max(3, ch // 5)), (cx + 3, cy), (cx, cy + max(3, ch // 5))], fill=palette[2], outline=palette[0])
            d.line([(x0 + 5, cy), (x0 + cw - 7, cy)], fill=palette[0], width=max(2, ch // 7))
            for k in range(3):
                d.ellipse((x0 + 5 + k * 5, cy - 2, x0 + 9 + k * 5, cy + 2), fill=palette[k % len(palette)])
        elif style == "bat":
            cx, cy = x0 + cw // 2, y0 + ch // 2
            size = min(cw, ch) // 3
            flap = int(math.sin(phase * math.tau * 2) * size * 0.5)
            for side in (-1, 1):
                d.polygon([(cx, cy), (int(cx + side * size * 2), cy - size + flap), (int(cx + side * size * 1.1), int(cy + size * 0.35)), (int(cx + side * size * 0.4), int(cy + size * 0.6))], fill=palette[0] if side < 0 else palette[1])
            rr = int(size * 0.35)
            d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), fill=palette[2])
        elif style == "wind":
            cx, cy = x0 + cw // 2, y0 + ch // 2
            for k in range(3):
                rr = min(cw, ch) * (0.24 + k * 0.11)
                d.arc((int(cx - rr), int(cy - rr * 0.55), int(cx + rr), int(cy + rr * 0.55)), start=200 + k * 30 + phase * 90, end=520 + k * 30 + phase * 90, fill=palette[k % len(palette)], width=max(1, ch // 18))
        elif style == "flame":
            cx, cy = x0 + cw // 2, y0 + ch // 2
            r = min(cw, ch) * 0.42
            for k, col in enumerate((palette[1], palette[0], palette[3])):
                rr = r * (1 - k * 0.24)
                pts = []
                for j in range(8):
                    a = phase * math.tau + j * math.tau / 8
                    ad = rr * (0.76 + 0.3 * math.sin(j * 2.4 + phase * 3))
                    pts.append((cx + math.cos(a) * ad, cy + math.sin(a) * ad * 1.15 - k * r * 0.12))
                d.polygon(pts, fill=col)
        elif style == "ice":
            cx, cy = x0 + cw // 2, y0 + ch // 2
            r = min(cw, ch) * 0.42
            for j in range(6):
                a = j * math.tau / 6 + phase * 0.9
                r2 = r * (0.6 + 0.38 * math.sin(phase * math.tau * 3 + j))
                d.line([(cx, cy), (int(cx + math.cos(a) * r2), int(cy + math.sin(a) * r2))], fill=palette[j % 3], width=max(1, int(r // 8)))
                d.ellipse((cx - 2, cy - 2, cx + 2, cy + 2), fill=palette[2])
        else:
            # Explosion / orb / generic impact burst.
            cx, cy = x0 + cw // 2, y0 + ch // 2
            rmax = min(cw, ch) * 0.46
            if "ball" in path or "orb" in path:
                r = rmax * (0.55 + 0.14 * math.sin(phase * math.tau * 2))
                for k, col in enumerate(reversed(palette[:4])):
                    rr = r * (1 - k * 0.22)
                    d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), fill=col)
                d.arc((cx - r * 1.4, cy - r * 0.4, cx + r * 1.4, cy + r * 0.4), 0, 360, fill=palette[2], width=max(1, ch // 18))
            else:
                r = rmax * (0.35 + 0.65 * (0.5 + 0.5 * math.sin(phase * math.tau + 0.6)))
                for j in range(12):
                    a = j * math.tau / 12 + phase * 1.7
                    rr = r * (0.75 + 0.25 * math.sin(j * 2.7 + phase * 5))
                    ex, ey = cx + math.cos(a) * rr, cy + math.sin(a) * rr
                    d.line([(cx, cy), (int(ex), int(ey))], fill=palette[j % len(palette)], width=max(1, int(r // 7)))
                d.ellipse((int(cx - r * 0.38), int(cy - r * 0.38), int(cx + r * 0.38), int(cy + r * 0.38)), fill=palette[2])
                d.ellipse((int(cx - r * 0.21), int(cy - r * 0.21), int(cx + r * 0.21), int(cy + r * 0.21)), fill=palette[0])
    return img


def draw_item_icon(d, x0, y0, cw, ch, path, pal, rng):
    cx, cy = x0 + cw // 2, y0 + ch // 2
    r = int(min(cw, ch) * 0.34)
    name = Path(path).stem
    if "weapon0" in name or "weapon9" in name:
        d.line([(cx - r, cy + r), (cx + r, cy - r)], fill=(190, 133, 74), width=max(2, r // 3))
        d.line([(cx + r * .2, cy + r * .1), (cx + r, cy - r)], fill=pal[2], width=max(2, r // 4))
    elif "weapon1" in name or "weapon3" in name:
        d.rounded_rectangle((cx - r, cy - r * .7, cx + r, cy + r * .7), radius=max(2, r // 4), fill=(142, 136, 150), outline=(230, 219, 201), width=1)
    elif "weapon2" in name or "weapon5" in name or "weapon11" in name:
        d.polygon([(cx - r * .2, cy + r), (cx + r * .75, cy - r), (cx + r, cy - r * .55), (cx + r * .2, cy + r)], fill=pal[2], outline=(50, 45, 40))
        d.line([(cx - r * .8, cy + r * .8), (cx - r * .2, cy + r)], fill=(200, 145, 82), width=max(2, r // 3))
    elif "weapon4" in name or "weapon7" in name:
        d.polygon([(cx - r * .9, cy + r * .3), (cx + r * .8, cy - r * .9), (cx + r, cy - r * .4), (cx - r * .7, cy + r * .8)], fill=pal[2], outline=(40, 40, 52))
        d.line([(cx - r, cy + r), (cx - r * .7, cy + r * .8)], fill=(221, 159, 83), width=max(2, r // 3))
    elif "weapon6" in name or "weapon8" in name:
        d.rounded_rectangle((cx - r * .5, cy - r, cx + r * .5, cy + r), radius=max(2, r // 3), fill=pal[2], outline=(240, 233, 210), width=1)
        d.rectangle((cx - r * .32, cy - r * .4, cx + r * .32, cy + r * .05), fill=(50, 140, 180))
    elif "weapon10" in name:
        d.pieslice((cx - r, cy - r, cx + r, cy + r), 180, 360, fill=pal[1], outline=pal[2], width=2)
        d.rectangle((cx - r, cy, cx + r, cy + r * .6), fill=pal[1], outline=pal[2], width=2)
    else:
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=pal[0], outline=pal[2], width=2)
        d.line([(cx - r * .4, cy), (cx + r * .4, cy)], fill=pal[1], width=2)


def hsl(h, s, l):
    import colorsys
    r, g, b = colorsys.hls_to_rgb(h / 360, l, s)
    return int(r * 255), int(g * 255), int(b * 255)


def generate_special_sprite(a, path, w, h, roster, sheet_lookup=None, sheet_meta=None):
    fname = Path(path).stem
    base = fname
    for suffix in ("_mirror",):
        if base.endswith(suffix):
            base = base[:-len(suffix)]
    # Mirrors are generated as mirrors of our own finished asset.
    if fname.endswith("_mirror"):
        normal_path = path.replace("_mirror.bmp", ".bmp")
        normal = RES_DIR / normal_path
        if normal.exists():
            img = ImageOps.mirror(Image.open(normal).convert("RGB"))
            save_bmp(img, RES_DIR / path)
            return
    # Main character portrait / small icon.
    ref = None
    for r in roster:
        if fname == r + "_f" or fname == r + "_s":
            ref = r
            break
    if ref and fname.endswith("_f"):
        info = roster[ref]
        c = info["colors"]
        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        for yy in range(h):
            t = yy / max(1, h - 1)
            col = mix(c["dark"], c["primary"], 0.14 + 0.52 * t)
            d.line([(0, yy), (w, yy)], fill=col + (255,))
        # Original orbital crest and glowing disc.
        cx, cy = w // 2, int(h * 0.42)
        for k, col in enumerate((c["secondary"], c["primary"], c["light"])):
            rr = int(w * (0.44 - k * 0.045))
            d.ellipse((cx - rr, cy - int(rr * .35), cx + rr, cy + int(rr * .35)), outline=col + (110,), width=2)
        rng = random.Random(hash(ref) & 0xffffffff)
        for _ in range(14):
            sx, sy = rng.randrange(w), rng.randrange(h)
            d.point((sx, sy), fill=c["light"] + (180,))
        fig = draw_character_cell(w, h, info, "idle", int(w * .5), int(h * .93), int(w * .45), int(h * .72), 0.1)
        img = Image.alpha_composite(img, fig)
        save_bmp(img, RES_DIR / path)
        return
    if ref and fname.endswith("_s"):
        info = roster[ref]
        c = info["colors"]
        img = Image.new("RGB", (w, h), BLACK)
        d = ImageDraw.Draw(img)
        r = max(2, min(w, h) // 2 - 2)
        d.ellipse((w // 2 - r, h // 2 - r, w // 2 + r, h // 2 + r), fill=c["primary"], outline=c["accent"])
        hr = max(2, r // 2)
        d.ellipse((w // 2 - hr, h // 2 - hr - 1, w // 2 + hr, h // 2 + hr - 1), fill=mix(c["primary"], c["dark"], 0.35), outline=c["dark"])
        d.rectangle((w // 2, h // 2 - 2, w // 2 + hr, h // 2 + 1), fill=c["accent"])
        save_bmp(img, RES_DIR / path)
        return
    if path in getattr(generate_special_sprite, "character_sheets", {}):
        return
    if sheet_lookup and path in sheet_lookup and sheet_meta and path in sheet_meta:
        meta = sheet_meta[path]
        img = generate_energy_sheet(a, path, w, h, meta=meta, palette=None, style=None)
    else:
        img = generate_energy_sheet(a, path, w, h, meta=None, palette=None, style=None)
    save_bmp(img, RES_DIR / path)


def generate_backgrounds(a):
    """Build coherent whole-stage worlds, then crop layer tiles from them.

    The layer layout comes from the original numeric bg.dat files. All painted
    pixels are original. Opaque layers receive a crop of the shared scene;
    keyed layers receive original silhouettes/decorations on a black key.
    """
    themes = {
        "bc": ((255, 96, 168), (105, 76, 226), (30, 58, 150)),
        "cuhk": ((255, 189, 112), (171, 95, 184), (32, 43, 118)),
        "ft": ((255, 132, 92), (167, 63, 118), (36, 32, 92)),
        "gw": ((255, 225, 132), (111, 157, 136), (25, 59, 96)),
        "hkc": ((124, 238, 255), (113, 94, 229), (28, 24, 82)),
        "lf": ((153, 255, 191), (62, 140, 156), (16, 48, 84)),
        "qi": ((255, 163, 222), (104, 172, 247), (27, 54, 138)),
        "sp": ((255, 106, 124), (125, 80, 166), (25, 29, 68)),
        "thv": ((255, 215, 143), (117, 170, 182), (28, 62, 102)),
        "template": ((255, 147, 221), (95, 142, 241), (26, 28, 86)),
    }
    # Parse decoded layer metadata from each background definition.
    bg_defs = {}
    for name in a.entries:
        if not (name.startswith("bg/") and name.endswith("bg.dat")):
            continue
        try:
            text = decode_character_record(a.read(name))
        except Exception:
            continue
        mwidth = re.search(r"\bwidth:\s*(\d+)", text)
        width = int(mwidth.group(1)) if mwidth else 1600
        layers = []
        for m in re.finditer(r"layer:\s*(\S+)(.*?)layer_end", text, re.S):
            path = m.group(1).replace("\\", "/").lower()
            fields = {k: int(v) for k, v in re.findall(r"(transparency|width|x|y|height|loop|cc|c1|c2):\s*(-?\d+)", m.group(2))}
            layers.append({"path": path, **fields})
        parts = name.split("/")
        theme_key = parts[2] if len(parts) > 2 else "template"
        bg_defs[name] = {"width": width, "layers": layers, "theme": theme_key}

    def make_world(theme_key, width, seed):
        rng = random.Random(seed)
        top, horizon, ground = themes.get(theme_key, themes["template"])
        W, H = width, 550
        world = Image.new("RGB", (W, H))
        d = ImageDraw.Draw(world)
        for y in range(H):
            if y < 360:
                t = y / 359
                c = mix((10, 11, 36), (top[0] // 4 + 8, top[1] // 4 + 9, top[2] // 4 + 28), min(1, t * 1.7))
                if t > 0.35:
                    c = mix(c, horizon, (t - 0.35) / 0.65 * 0.62)
            else:
                t = (y - 360) / 189
                c = mix((18, 15, 52), mix(ground, (8, 10, 34), 0.32), t)
            d.line([(0, y), (W, y)], fill=c)
        # Stars only in the upper sky.
        for _ in range(max(50, W // 5)):
            x, y = rng.randrange(W), rng.randrange(80, 330)
            rr = rng.choice((0, 0, 1, 1, 2))
            d.ellipse((x - rr, y - rr, x + rr, y + rr), fill=mix(top, (255, 255, 255), 0.72))
        # Two original moons/planets per world.
        for k in range(2):
            cx = rng.randrange(90, W - 90)
            cy = rng.randrange(155, 270)
            rad = rng.randrange(42, 86)
            col = hsl((hashlib.sha1((theme_key + str(k)).encode()).digest()[0] + k * 88) % 360, 0.7, 0.62)
            d.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), fill=mix(col, horizon, 0.35), outline=mix(col, (255, 255, 255), .6), width=3)
            d.ellipse((cx - rad * 1.7, cy - rad * .32, cx + rad * 1.7, cy + rad * .34), outline=mix(col, (255, 235, 255), .68), width=3)
            d.ellipse((cx - rad * .72, cy - rad * .74, cx + rad * .36, cy + rad * .28), fill=mix(col, (255, 245, 255), .35))
        # Distant crystal/architecture skyline, themed by background.
        base_y = 360
        for _ in range(max(10, W // 72)):
            tx = rng.randrange(-30, W + 30)
            tw = rng.randrange(22, 66)
            th = rng.randrange(40, 140)
            col = hsl((rng.randrange(180, 320) + (hashlib.md5(theme_key.encode()).digest()[0])) % 360, .55, rng.uniform(.3, .48))
            pts = [(tx - tw * .55, base_y + 6), (tx - tw * .22, base_y - th * .5), (tx, base_y - th),
                   (tx + tw * .22, base_y - th * .45), (tx + tw * .58, base_y + 6)]
            d.polygon(pts, fill=col)
            if theme_key in ("ft", "thv", "cuhk"):
                # Pagoda-style roof tiers for architectural stages.
                for tier in range(2 + rng.randrange(3)):
                    ty = base_y - th + tier * 17
                    d.line([(tx - tw * .65, ty + 8), (tx, ty - 2), (tx + tw * .65, ty + 8)], fill=mix(col, (255, 213, 147), .58), width=3)
            else:
                d.line([pts[1], pts[2], pts[3]], fill=mix(col, (235, 245, 255), .58), width=2)
        # Perspective energy floor.
        for i in range(-10, W // 42 + 10):
            x0 = W / 2 + (i - W / 84) * 34
            x1 = W / 2 + (i - W / 84) * 160
            d.line([(int(x0), 360), (int(x1), H)], fill=mix(ground, horizon, .38), width=1)
        for row in range(9):
            yy = int(360 + (H - 360) * (row / 8) ** 1.45)
            d.line([(0, yy), (W, yy)], fill=mix(ground, horizon, .2 + row * .035), width=1 if row < 5 else 2)
        # Horizon glow and a few original floating prisms.
        d.line([(0, 360), (W, 360)], fill=mix(top, (255, 245, 255), .55), width=2)
        for _ in range(max(7, W // 180)):
            x, y = rng.randrange(W), rng.randrange(250, 345)
            r = rng.randrange(3, 8)
            col = hsl(rng.randrange(360), .76, .68)
            d.polygon([(x, y - r * 2), (x + r, y), (x, y + r * 2), (x - r, y)], fill=col)
        return world

    # Build a world per background definition and crop each placed layer from it.
    for def_index, (name, bg) in enumerate(sorted(bg_defs.items())):
        theme_key = bg["theme"]
        seed = int(hashlib.sha1(name.encode()).hexdigest()[:8], 16)
        world = make_world(theme_key, max(800, bg["width"]), seed)
        W, H = world.size
        # First occurrence of every layer path controls its crop; repeated tiles repeat that artwork.
        layer_by_path = {}
        for layer in bg["layers"]:
            layer_by_path.setdefault(layer["path"], layer)
        for path, layer in layer_by_path.items():
            target = RES_DIR / path
            if not target.exists():
                continue
            try:
                tw, th, _, _ = bmp_size(a.read(path))
            except Exception:
                continue
            transp = layer.get("transparency", 0)
            xoff = layer.get("x", 0)
            yoff = layer.get("y", 0)
            out = Image.new("RGB", (tw, th), BLACK)
            if transp == 0:
                # Opaque layer: crop the shared original world, wrapping around stage width.
                for yy in range(th):
                    gy = min(H - 1, max(0, yoff + yy))
                    for xx in range(tw):
                        gx = (xoff + xx) % W
                        out.putpixel((xx, yy), world.getpixel((gx, gy)))
            else:
                # Keyed layer: original pixel-art silhouettes/crystals on a black transparency key.
                od = ImageDraw.Draw(out)
                rng = random.Random(hashlib.md5(path.encode()).hexdigest())
                col = hsl((hashlib.md5(path.encode()).digest()[0] + 80) % 360, .62, .48)
                # Scenic band along the bottom; gaps stay transparent so lower layers show through.
                for k in range(max(5, tw // 95)):
                    cx = rng.randrange(-15, tw + 15)
                    cw = rng.randrange(18, max(35, tw // 9))
                    ch = rng.randrange(max(10, th // 5), max(16, int(th * .8)))
                    by = th - 1
                    pts = [(cx - cw * .55, by), (cx - cw * .18, by - ch * .6), (cx + cw * .06, by - ch),
                           (cx + cw * .3, by - ch * .48), (cx + cw * .64, by)]
                    od.polygon(pts, fill=col)
                    od.line([pts[1], pts[2], pts[3]], fill=shade(col, 65), width=2)
                if "grass" in path or "hill" in path or "forest" in path or "land" in path:
                    for k in range(max(20, tw // 13)):
                        gx = rng.randrange(tw)
                        gy = rng.randrange(max(0, th - 24), th)
                        gh = rng.randrange(4, 15)
                        od.line([(gx, gy), (gx + rng.randrange(-4, 5), gy - gh)], fill=shade(col, 48), width=2)
            save_bmp(out, target)
    # Any background resource not named by a layer list gets a self-contained original tile.
    for index, path in enumerate(sorted(n for n in a.entries if n.startswith("bg/") and n.endswith(".bmp"))):
        if (RES_DIR / path).exists():
            continue
        w, h, _, _ = bmp_size(a.read(path))
        theme_key = path.split("/")[2] if len(path.split("/")) > 2 else "template"
        try:
            ww = max(w, 800)
            world = make_world(theme_key, ww, int(hashlib.md5(path.encode()).hexdigest()[:8], 16))
        except Exception:
            world = Image.new("RGB", (w, h), hsl((index * 57) % 360, .5, .3))
        crop = world.crop((0, 0, min(w, ww), min(h, 550)))
        if crop.size != (w, h):
            crop = crop.resize((w, h))
        save_bmp(crop, RES_DIR / path)


def generate_ui_bmps(a: Lf2Archive, pe):
    exe = a.read("lf2.exe")
    for name, dib in pe:
        w, h, bpc = dib_size(dib)
        lname = name.lower()
        if lname.startswith("menu_back"):
            w, h = 794, 550
        img = make_ui_bitmap(lname, w, h)
        save_bmp(img, PE_DIR / (lname + ".bmp"))


def font_glyph(ch, color=(244, 242, 255), outline=(30, 24, 64)):
    cell = Image.new("RGBA", (8, 16), (0, 0, 0, 0))
    d = ImageDraw.Draw(cell)
    if ch == " ":
        return cell
    try:
        font = ImageFont.truetype("C:/Windows/Fonts/consola.ttf", 13)
    except Exception:
        font = ImageFont.load_default()
    text = ch
    try:
        bbox = d.textbbox((0, 0), text, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        ox = max(0, (8 - tw) // 2 - bbox[0])
        oy = max(0, (16 - th) // 2 - bbox[1])
        # A one-pixel outline keeps glyphs legible over bright effects.
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            d.text((ox + dx, oy + dy), text, font=font, fill=outline + (255,))
        d.text((ox, oy), text, font=font, fill=color + (255,))
    except Exception:
        pass
    return cell


def make_word_atlas(w, h, color, outline):
    atlas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    for code in range(256):
        ch = chr(code) if 32 <= code < 127 else " "
        glyph = font_glyph(ch, color, outline)
        atlas.alpha_composite(glyph, ((code % 16) * 16, (code // 16) * 16 + 1))
    # A few Latin-1 punctuation/named accented letters get their own glyphs.
    for code in range(160, 256):
        ch = bytes([code]).decode("latin1")
        if ch.isalpha():
            glyph = font_glyph(ch, color, outline)
            atlas.alpha_composite(glyph, ((code % 16) * 16, (code // 16) * 16 + 1))
    return atlas


def make_ui_bitmap(name, w, h):
    img = Image.new("RGB", (w, h), BLACK)
    d = ImageDraw.Draw(img)
    seed = int(hashlib.sha1(name.encode()).hexdigest()[:8], 16)
    rng = random.Random(seed)
    low = name.lower()
    if low.startswith("words"):
        variant = int(re.sub(r"\D", "", low) or "0")
        fills = [(246, 244, 255), (117, 178, 255), (255, 122, 135), (138, 240, 162), (255, 220, 130), (255, 132, 235)]
        outlines = [(55, 47, 97), (12, 35, 72), (73, 16, 24), (19, 62, 30), (85, 53, 8), (72, 17, 94)]
        return make_word_atlas(w, h, fills[variant % 6], outlines[variant % 6])
    if low.startswith("menu_back"):
        hue = rng.randrange(360)
        for y in range(h):
            t = y / max(1, h - 1)
            col = mix(hsl(hue, .6, .08), hsl((hue + 60) % 360, .62, .30), t) if t < .58 else mix(hsl((hue + 60) % 360, .62, .30), hsl((hue + 110) % 360, .58, .42), (t - .58) / .42)
            d.line([(0, y), (w, y)], fill=col)
        cx, cy, rr = int(w * .55), int(h * .48), max(24, min(w, h) // 4)
        d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), fill=hsl((hue + 190) % 360, .62, .64), outline=hsl((hue + 150) % 360, .7, .85), width=2)
        d.ellipse((cx - rr * 1.5, cy - rr * .29, cx + rr * 1.5, cy + rr * .32), outline=hsl((hue + 165) % 360, .8, .78), width=3)
        for _ in range(42):
            sx, sy = rng.randrange(w), rng.randrange(h)
            d.ellipse((sx - 1, sy - 1, sx + 1, sy + 1), fill=(235, 230, 255))
        # Isometric arena floor.
        floor_y = int(h * .68)
        for i in range(-5, 16):
            d.line([(w // 2 + (i - 5) * w // 20, floor_y), (i * w // 6 - w // 2, h)], fill=hsl((hue + 175) % 360, .62, .32), width=1)
        for j in range(1, 6):
            yy = floor_y + int((h - floor_y) * (j / 6) ** 1.6)
            d.line([(0, yy), (w, yy)], fill=hsl((hue + 190) % 360, .56, .32), width=1)
        return img
    if low == "menu_clip":
        # Logo crops used by title.lua/launch.lua, highlight strips, and button crops.
        img = Image.new("RGB", (w, h), BLACK)
        d = ImageDraw.Draw(img)
        try:
            big = ImageFont.truetype("C:/Windows/Fonts/impact.ttf", 58)
            small = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 15)
            tiny = ImageFont.truetype("C:/Windows/Fonts/consolab.ttf", 10)
        except Exception:
            big = small = tiny = ImageFont.load_default()
        d.text((4, 38), "PRISM", font=big, fill=(249, 242, 255))
        d.text((215, 42), "RIOT", font=big, fill=(255, 125, 218))
        d.polygon([(454, 52), (485, 70), (467, 101), (436, 84)], fill=(92, 228, 255), outline=(248, 242, 255))
        for box in ((535, 105, 256, 26), (535, 137, 256, 26), (535, 168, 256, 29),
                    (643, 426, 151, 26), (489, 426, 151, 26)):
            x, y, ww, hh = box
            d.rounded_rectangle((x, y, x + ww - 1, y + hh - 1), radius=6, fill=(45, 66, 136), outline=(112, 235, 255), width=2)
            d.line((x + 12, y + hh // 2, x + ww - 12, y + hh // 2), fill=(255, 179, 230), width=2)
        # A few small button crops elsewhere in the atlas get readable micro labels.
        d.text((538, 422), "OPEN", font=tiny, fill=(245, 240, 255))
        return img
    if low == "menu_clip5":
        img = Image.new("RGB", (w, h), BLACK)
        d = ImageDraw.Draw(img)
        try:
            title = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 14)
            small = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 14)
        except Exception:
            title = small = ImageFont.load_default()
        # Main launch menu block at (0,0,282,181), drawn at viewport (263,202).
        d.rounded_rectangle((0, 0, 281, 180), radius=11, fill=(9, 12, 40), outline=(116, 179, 255), width=2)
        for i, lab in enumerate(("GAME START", "NETWORK GAME", "CONTROLS", "RECORDING", "WEBSITE", "OPTIONS")):
            y = 10 + i * 28
            d.rounded_rectangle((8, y, 274, y + 21), radius=5, fill=(19, 26, 69) if i % 2 else (24, 20, 67))
            d.text((17, y + 2), lab, font=title, fill=(245, 243, 255))
            d.ellipse((258, y + 7, 264, y + 13), fill=(118, 237, 255))
        for x, y in ((285, 0), (285, 32)):
            d.rounded_rectangle((x, y, x + 239, y + 26), radius=6, fill=(44, 70, 138), outline=(255, 139, 221), width=2)
        return img
    if low == "menu_clip3":
        img = Image.new("RGB", (w, h), BLACK)
        d = ImageDraw.Draw(img)
        try:
            title = ImageFont.truetype("C:/Windows/Fonts/impact.ttf", 52)
            menu_font = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 16)
        except Exception:
            title = menu_font = ImageFont.load_default()
        # Original title.lua uses (0,116,305,213) at (244,206) for the title/menu composition.
        d.rounded_rectangle((0, 116, 304, 328), radius=12, fill=(11, 13, 46), outline=(105, 183, 255), width=2)
        d.text((10, 126), "PRISM", font=title, fill=(249, 243, 255))
        d.text((10, 168), "RIOT", font=title, fill=(255, 125, 218))
        labels = ("VERSUS", "STAGE", "CHAMPIONSHIP", "TEAM CHAMPIONSHIP", "BATTLE", "DEMO", "REPLAY", "QUIT")
        row_targets = (204, 231, 258, 285, 311, 339, 366, 394)
        for i, lab in enumerate(labels):
            y = max(0, row_targets[i] - 206 + 2)
            d.text((24, y), lab, font=menu_font, fill=(235, 236, 255))
        # Eight highlight slabs which title.lua blits at its own target positions.
        boxes = ((32, 331, 210, 22), (18, 358, 238, 24), (0, 385, 275, 23), (0, 412, 275, 24),
                 (33, 438, 206, 24), (42, 466, 188, 23), (0, 493, 277, 25), (55, 521, 165, 23))
        for x, y, ww, hh in boxes:
            d.rounded_rectangle((x, y, x + ww - 1, y + hh - 1), radius=5, fill=(62, 70, 150), outline=(132, 234, 255), width=2)
        return img
    if low == "charmenu":
        # 705x487 roster backdrop (drawn at 40,33). Keep it quiet so original slot UI and portraits read clearly.
        for yy in range(h):
            t = yy / max(1, h - 1)
            col = mix((10, 11, 38), (22, 25, 72), t) if t < .58 else mix((22, 25, 72), (38, 29, 86), (t - .58) / .42)
            d.line([(0, yy), (w, yy)], fill=col)
        d.rounded_rectangle((0, 0, w - 1, h - 1), radius=14, outline=(96, 151, 235), width=2)
        cx, cy = w // 2, int(h * .38)
        for k in range(5):
            rr = int(w * (.43 - k * .06))
            d.ellipse((cx - rr, cy - int(rr * .21), cx + rr, cy + int(rr * .21)), outline=hsl((k * 49 + 190) % 360, .7, .55), width=2)
        try:
            font_big = ImageFont.truetype("C:/Windows/Fonts/impact.ttf", 36)
            font_small = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 12)
        except Exception:
            font_big = font_small = ImageFont.load_default()
        d.text((20, 7), "PRISM RIOT / CHOOSE YOUR RADIANT", font=font_small, fill=(185, 228, 255))
        d.text((w - 196, h - 39), "LOCAL VERSUS", font=font_big, fill=(80, 94, 174))
        for _ in range(32):
            sx, sy = rng.randrange(w), rng.randrange(h)
            rr = rng.choice((0, 0, 1, 2))
            d.ellipse((sx - rr, sy - rr, sx + rr, sy + rr), fill=hsl(rng.randrange(360), .55, .7))
        return img
    if low == "lf2_cursor":
        pts = [(1, 1), (w - 3, h // 2), (w // 2, h // 2 + 2), (w // 2 + 3, h - 1), (w // 2 - 1, h - 2), (w // 2 - 3, h // 2 + 3)]
        d.polygon([(w * x // 11, h * y // 19) for x, y in pts], fill=(125, 242, 255), outline=(250, 238, 255))
        return img
    if low == "lf2_cursor2":
        d.ellipse((2, 2, w - 3, h - 3), outline=(255, 150, 225), width=3)
        d.line([(w * .5, 0), (w * .5, h - 1)], fill=(255, 236, 174), width=2)
        d.line([(0, h * .5), (w - 1, h * .5)], fill=(255, 236, 174), width=2)
        return img
    if low == "bars":
        # 150x50 source atlas: horizontal meter gradients and frames.
        for yy in range(0, 20):
            col = mix((28, 36, 95), (75, 219, 236), yy / 19)
            d.line([(0, yy), (w, yy)], fill=col)
        for yy in range(20, 30):
            d.line([(0, yy), (w, yy)], fill=(110, 250, 209) if yy < 25 else (255, 147, 202))
        d.rectangle((0, 30, w - 1, h - 1), outline=(160, 190, 255), width=1)
        d.line([(0, 36), (w, 36)], fill=(70, 90, 180), width=1)
        return img
    if low.startswith("score_board"):
        for yy in range(h):
            col = mix((15, 19, 58), (31, 25, 82), yy / max(1, h - 1))
            d.line([(0, yy), (w, yy)], fill=col)
        d.rectangle((0, 0, w - 1, h - 1), outline=(110, 118, 196), width=1)
        d.line([(9, h - 2), (w - 9, h - 2)], fill=(119, 226, 255), width=1)
        for xx in range(8, w - 8, 18):
            d.point((xx, 5), fill=(211, 176, 255))
        return img
    if low in ("pause", "demo", "win_alive", "win_dead", "lose_dead"):
        col = (255, 226, 143) if "win" in low else ((115, 247, 187) if low == "demo" else (244, 140, 228))
        for yy in range(h):
            d.line([(0, yy), (w, yy)], fill=mix((12, 15, 44), col, 0.2))
        d.rectangle((0, 0, w - 1, h - 1), outline=col, width=2)
        for xx in range(5, w - 4, 9):
            d.line([(xx, 5), (xx + 4, 5)], fill=col, width=2)
        return img
    if low == "shadow1":
        d.ellipse((0, 0, w - 1, h - 1), fill=(25, 24, 56), outline=(52, 52, 88))
        return img
    if low == "frame":
        for yy in range(h):
            d.line([(0, yy), (w, yy)], fill=mix((9, 12, 42), (22, 26, 73), yy / max(1, h - 1)))
        d.rectangle((0, 0, w - 1, h - 1), outline=(103, 227, 255), width=2)
        d.rectangle((4, 4, w - 5, h - 5), outline=(92, 72, 170), width=1)
        return img
    if low == "rface":
        d.rounded_rectangle((4, 4, w - 5, h - 5), radius=12, fill=(23, 24, 68), outline=(120, 236, 255), width=2)
        d.ellipse((w // 2 - w // 5, h // 3 - h // 5, w // 2 + w // 5, h // 3 + h // 5), fill=(152, 133, 255), outline=(232, 239, 255), width=2)
        d.polygon([(w * .3, h * .75), (w * .42, h * .52), (w * .58, h * .52), (w * .7, h * .75)], fill=(104, 88, 224), outline=(220, 224, 255))
        return img
    if low == "spark":
        # Hit-spark atlas: neutral alternating starbursts, tinted by the game.
        for yy in range(0, h, 64):
            for xx in range(0, w, 64):
                if xx + 32 >= w or yy + 32 >= h:
                    continue
                cx, cy = xx + 24, yy + 16
                for j in range(8):
                    a = j * math.tau / 8 + (xx + yy) * 0.015
                    rr = 10 + (j % 3) * 3
                    d.line([(cx, cy), (cx + math.cos(a) * rr, cy + math.sin(a) * rr)], fill=(250, 246, 255), width=2)
                d.ellipse((cx - 4, cy - 4, cx + 4, cy + 4), fill=(255, 231, 168))
        return img
    if low in ("cm1", "cm2", "cm3", "cm4", "cm5", "cma", "cma2", "cmc", "cs2", "cs3", "cs4", "cs5", "cs6"):
        col = hsl(180 + rng.randrange(120), .78, .6)
        for yy in range(h):
            d.line([(0, yy), (w, yy)], fill=mix((8, 12, 42), col, yy / max(1, h - 1) * .65))
        d.rectangle((1, 1, w - 2, h - 2), outline=col, width=2)
        count = 3 + rng.randrange(4)
        for k in range(count):
            cx = w * (k + 1) / (count + 1)
            d.polygon([(cx - w * .045, h * .28), (cx, h * .58), (cx + w * .045, h * .28), (cx, h * .42)], fill=col)
        return img
    # Large generic art panels (menu_clip*, battlemode, charmobile, ending, etc.).
    hue = rng.randrange(360)
    for yy in range(h):
        t = yy / max(1, h - 1)
        col = mix(hsl(hue, .62, .10), hsl((hue + 70) % 360, .62, .34), t)
        d.line([(0, yy), (w, yy)], fill=col)
    # Faceted ribbons and stars keep every slice visually original even when the original layout clips it.
    for k in range(7):
        x0, y0 = rng.randrange(w), rng.randrange(h)
        x1, y1 = x0 + rng.randrange(max(12, w // 4), max(13, w)), y0 + rng.randrange(-h // 5, h // 5 + 1)
        col = hsl((hue + 80 + k * 24) % 360, .72, .55)
        d.line([(x0, y0), (x1, y1)], fill=col, width=max(2, w // 90))
    for _ in range(max(14, w * h // 1800)):
        sx, sy = rng.randrange(w), rng.randrange(h)
        r = rng.choice((1, 1, 2, 3))
        d.polygon([(sx, sy - r * 2), (sx + r, sy), (sx, sy + r * 2), (sx - r, sy)], fill=hsl((hue + 190) % 360, .78, .75))
    d.rectangle((0, 0, w - 1, h - 1), outline=hsl((hue + 180) % 360, .72, .65), width=1)
    return img


# ---------------------------------------------------------------------------
# Original synthesized audio
# ---------------------------------------------------------------------------

def write_wav(path: Path, samples, rate=22050):
    path.parent.mkdir(parents=True, exist_ok=True)
    peak = max((abs(v) for v in samples), default=1.0)
    if peak > 0.96:
        samples = [v * 0.96 / peak for v in samples]
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, v)) * 32767)) for v in samples))


def synth_sfx(index: int, name: str, duration=0.28, rate=22050):
    rng = random.Random(index * 7717 + len(name) * 53)
    count = int(duration * rate)
    samples = []
    kind = index % 9 if index < 100 else 9
    for i in range(count):
        t = i / rate
        u = i / max(1, count - 1)
        env = math.sin(math.pi * min(1, u * 1.05)) ** 0.7 * (1 - u) ** 1.25
        if kind in (0, 1):  # sharp hits
            f = 170 + 50 * math.sin(index) * (1 - u * .55)
            v = math.sin(math.tau * f * t) * 0.7 + rng.uniform(-1, 1) * 0.32 * (1 - u) ** 2
        elif kind in (2, 3):  # sweeps and whooshes
            f = 300 + 900 * u + 120 * math.sin(index)
            v = math.sin(math.tau * (f * t * .6)) * .36 + rng.uniform(-1, 1) * .25 * math.sin(math.pi * u)
        elif kind in (4, 5):  # guard / metallic
            v = math.sin(math.tau * (620 + index * 13) * t) * .38 + math.sin(math.tau * 1240 * t) * .25 + rng.uniform(-1, 1) * .12
        elif kind in (6, 7):  # low impacts
            f = 95 - 50 * u
            v = math.sin(math.tau * f * t) * .8 + math.sin(math.tau * 47 * t) * .3 + rng.uniform(-1, 1) * .12
        else:  # chimes and menu blips
            base = 440 * 2 ** (((index * 7) % 12) / 12)
            v = (math.sin(math.tau * base * t) + .35 * math.sin(math.tau * base * 2 * t)) * .43
        samples.append(v * env * 0.72)
    return samples


def synth_music(index: int, name: str, duration=16.0, rate=22050):
    rng = random.Random(index * 6541 + len(name))
    # Short seamless-ish loops; each uses a different minor/major pentatonic motif and rhythm.
    root = 55 * 2 ** (((index * 5) % 12) / 12)
    scale = [0, 3, 5, 7, 10, 12, 15, 12, 10, 7, 5, 3]
    bpm = 96 + (index * 17) % 48
    beat = 60 / bpm
    count = int(duration * rate)
    samples = [0.0] * count
    for step in range(int(duration / (beat / 2)) + 1):
        st = step * beat / 2
        bass_f = root * (1 if step % 8 < 4 else 1.5)
        notes = [bass_f, root * 2 ** (scale[(step * 3 + index) % len(scale)] / 12) * 2]
        for ni, f in enumerate(notes):
            start = int(st * rate)
            length = int((beat * (0.85 if ni == 0 else 0.35)) * rate)
            for j in range(length):
                if start + j >= count:
                    break
                t = j / rate
                env = min(1, t / .015) * math.exp(-t * (3.0 if ni == 0 else 5.0))
                wave_ = math.sin(math.tau * f * t) * .72 + (math.sin(math.tau * f * 2 * t) * .18 if ni else math.sin(math.tau * f * .5 * t) * .12)
                samples[start + j] += wave_ * env * (0.17 if ni == 0 else 0.105)
        if step % 4 == 0:
            start = int(st * rate)
            length = min(count - start, int(.13 * rate))
            for j in range(max(0, length)):
                t = j / rate
                samples[start + j] += (rng.uniform(-1, 1) * .1 + math.sin(math.tau * 58 * t) * .24) * math.exp(-t * 28)
        if step % 2 == 1:
            start = int(st * rate)
            length = min(count - start, int(.035 * rate))
            for j in range(max(0, length)):
                samples[start + j] += rng.uniform(-1, 1) * .035 * math.exp(-j / rate * 70)
    return samples


def generate_audio(a):
    wavs = [n for n in a.entries if n.endswith(".wav")]
    for i, path in enumerate(sorted(wavs)):
        idx = 100 + i if "/m_" in path else i + 1
        if "/m_" in path:
            name = path
            # Menu sounds: bright chimes.
            samples = synth_sfx(900 + i, name, 0.2)
        else:
            samples = synth_sfx(int(re.sub(r"\D", "", Path(path).stem) or i + 1), path, 0.22 if i % 3 else 0.35)
        write_wav(RES_DIR / path, samples)
    wmas = [n for n in a.entries if n.endswith(".wma")]
    for i, path in enumerate(sorted(wmas)):
        samples = synth_music(i, path, 16.0)
        wav_path = RES_DIR / path
        write_wav(wav_path, samples)
        # OpenLF2's published FFmpeg build only enables the ASF demuxer and wmav2
        # decoder, so music must be real WMA v2 rather than a WAV with a .wma name.
        try:
            import imageio_ffmpeg
            ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
            encoded = wav_path.with_suffix(".encoded.wma")
            subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-i", str(wav_path),
                            "-c:a", "wmav2", "-b:a", "96k", "-ar", "44100", "-ac", "2", str(encoded)],
                           check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            encoded.replace(wav_path)
        except Exception as error:
            raise RuntimeError("WMA v2 encoding is required for OpenLF2 music: " + str(error))


# ---------------------------------------------------------------------------
# Asset manifest and orchestration
# ---------------------------------------------------------------------------

def asset_lines():
    lines = []
    for directory in (RES_DIR, PE_DIR):
        for file in sorted(directory.rglob("*")):
            if not file.is_file():
                continue
            rel = file.relative_to(ASSET_DIR).as_posix()
            resource = MOD_RESOURCE + rel
            lines.append(f"asset={resource}|assets/{rel}")
    return lines


def write_manifest():
    manifest = MOD_DIR / "package.manifest"
    lines = [
        "id=prism-reskin", "version=1", "api=1", "requires=base@1",
        "extend=base/ui/flow|flow.lua",
        "replace=base/ui/launch|launch.lua",
        "module=move_guide|move_guide.lua",
    ]
    lines += asset_lines()
    manifest.write_text("\n".join(lines) + "\n", encoding="ascii")


def main():
    global roster
    roster = load_roster()
    a = Lf2Archive(INSTALLER)
    RES_DIR.mkdir(parents=True, exist_ok=True)
    PE_DIR.mkdir(parents=True, exist_ok=True)
    exe = a.read("lf2.exe")
    pe = list(pe_bitmap_resources(exe))
    print("Generating backgrounds...")
    generate_backgrounds(a)
    print("Generating character sheets...")
    generate_character_sheets(a, roster)
    # Build sheet metadata for all remaining records (effect/ball/weapon sheets).
    sheet_lookup = {}
    for name in a.entries:
        if name.startswith("data/") and name.endswith(".dat"):
            try:
                rec = parse_record(a, name[5:-4])
            except Exception:
                continue
            for sheet in rec["sheets"]:
                try:
                    w, h, _, _ = bmp_size(a.read(sheet["path"]))
                    sheet["w"], sheet["h"] = w, h
                    sheet_lookup[sheet["path"]] = sheet
                except Exception:
                    pass
    print("Generating auxiliary sprites and portraits...")
    bmp_names = sorted(n for n in a.entries if n.endswith(".bmp"))
    for path in bmp_names:
        target = RES_DIR / path
        if target.exists():
            continue
        try:
            w, h, _, _ = bmp_size(a.read(path))
        except Exception:
            continue
        if path.startswith("sprite/sys/") and path.replace("_mirror.bmp", ".bmp") != path and (RES_DIR / path.replace("_mirror.bmp", ".bmp")).exists():
            img = ImageOps.mirror(Image.open(RES_DIR / path.replace("_mirror.bmp", ".bmp")).convert("RGB"))
            save_bmp(img, target)
            continue
        if path.startswith("sprite/sys/"):
            stem = Path(path).stem
            portrait_ref = next((r for r in roster if stem in (r + "_f", r + "_s")), None)
            if portrait_ref:
                generate_special_sprite(a, path, w, h, roster)
                continue
        style = None
        if path.startswith("sprite/sys/"):
            base = Path(path).stem
            if "weapon" in base:
                style = "weapon"
            elif "ball" in base:
                style = "ball"
            elif "arrow" in base:
                style = "arrow"
            elif "bat" in base:
                style = "bat"
            elif "wind" in base:
                style = "wind"
            elif "flame" in base or "firen" in base or "fire" in base:
                style = "flame"
            elif "freeze" in base or "ice" in base or "col" in base or "firzen_up" in base:
                style = "ice"
            else:
                style = "burst"
        meta = sheet_lookup.get(path)
        if style == "weapon":
            meta = None
        img = generate_energy_sheet(a, path, w, h, meta=meta, style=style)
        save_bmp(img, target)
        # Explicit mirror partners created by the rule loop above; if the normal came later, catch it now.
    for path in bmp_names:
        if "_mirror.bmp" in path and not (RES_DIR / path).exists():
            normal = RES_DIR / path.replace("_mirror.bmp", ".bmp")
            if normal.exists():
                save_bmp(ImageOps.mirror(Image.open(normal).convert("RGB")), RES_DIR / path)
    print("Generating original UI bitmaps and font atlases...")
    generate_ui_bmps(a, pe)
    print("Synthesizing original SFX and music...")
    generate_audio(a)
    print("Writing manifest...")
    write_manifest()
    print("Compacting generated BMPs into paletted RLE8 (OpenLF2-readable)...")
    stats = compact_tree(force=True)
    print(f"BMP footprint: {stats['before'] / 1048576:.1f} MB -> {stats['after'] / 1048576:.1f} MB")
    print("Generated files:", sum(1 for _ in ASSET_DIR.rglob('*') if _.is_file()))


if __name__ == "__main__":
    main()
