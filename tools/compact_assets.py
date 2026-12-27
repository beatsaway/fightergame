"""Store generated art as compact 8-bit RLE8 BMPs.

OpenLF2's own bitmap decoder supports BITMAPINFOHEADER 8-bit RLE8, so the
palette/RLE encoding is transparent to the engine. This is presentation
compression only; it never touches rules, frame data, scripts or audio.

Usage:
    python tools/compact_assets.py             # convert the mod's BMPs in place
    python tools/compact_assets.py --force     # re-encode already-compressed BMPs
"""
from __future__ import annotations

import argparse
import struct
import time
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
ASSET_DIR = ROOT / "mods" / "prism-reskin" / "assets"


def _rle8_rows(indices: np.ndarray, width: int, height: int) -> bytes:
    """Encode indexed pixels as bottom-up RLE8 rows, including end escapes."""
    data = indices.tobytes()
    rows: list[bytes] = []
    for y in range(height - 1, -1, -1):
        row = data[y * width:(y + 1) * width]
        x = 0
        buf = bytearray()
        while x < width:
            value = row[x]
            run = 1
            while x + run < width and row[x + run] == value and run < 255:
                run += 1
            if run >= 3:
                buf += bytes((run, value))
                x += run
                continue
            start = x
            while x < width and x - start < 254:
                value = row[x]
                same = 1
                while x + same < width and row[x + same] == value and same < 255:
                    same += 1
                if same >= 3:
                    break
                x += 1
            count = x - start
            if count >= 3:
                buf += bytes((0, count))
                buf += row[start:x]
                if count & 1:
                    buf.append(0)
            else:
                # RLE absolute mode needs at least three bytes; short runs use run mode.
                for position in range(start, x):
                    buf += bytes((1, row[position]))
        buf += b"\0\0"       # end of scanline
        rows.append(bytes(buf))
    return b"".join(rows) + b"\0\1"   # end of bitmap


def encode_rle8_bmp(image: Image.Image) -> bytes:
    """Encode an image as an 8-bit paletted, RLE8-compressed BMP.

    Exact pure RGB black is reserved for palette index 0 (OpenLF2's sprite
    colour key). Images with at most 255 other colours keep their exact
    colours. More colourful generated images are median-cut quantised to
    <=255 colours plus the reserved black key. Dithering is disabled so black
    pixels never bleed into the transparency key.
    """
    rgb = image.convert("RGB")
    width, height = rgb.size
    arr = np.asarray(rgb)
    black = (arr[:, :, 0] == 0) & (arr[:, :, 1] == 0) & (arr[:, :, 2] == 0)
    listed = rgb.getcolors(256)
    has_black = any(color == (0, 0, 0) for _, color in (listed or []))
    exact = listed is not None and (len(listed) <= 255 or (has_black and len(listed) <= 256))
    if exact:
        others = sorted(color for _, color in listed if color != (0, 0, 0))
        palette = [(0, 0, 0)] + others[:255]
        lookup = np.zeros(1 << 24, dtype=np.uint8)
        for index, (r, g, b) in enumerate(palette[1:], start=1):
            lookup[(r << 16) | (g << 8) | b] = index
        packed = (arr[:, :, 0].astype(np.uint32) << 16) | (arr[:, :, 1].astype(np.uint32) << 8) | arr[:, :, 2].astype(np.uint32)
        indices = lookup[packed]
        indices[black] = 0
    else:
        # Quantise only non-key pixels: keep pure black as palette index 0.
        q = rgb.quantize(colors=255, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
        old = np.frombuffer(q.tobytes(), dtype=np.uint8).reshape(height, width)
        indices = np.where(black, 0, old.astype(np.uint16) + 1).astype(np.uint8)
        raw = q.getpalette()[:255 * 3]
        palette = [(0, 0, 0)]
        for i in range(0, len(raw), 3):
            color = (raw[i], raw[i + 1], raw[i + 2])
            # A palette black that is not the key would disappear; nudge it by 1.
            palette.append((0, 0, 1) if color == (0, 0, 0) else color)
    while len(palette) < 256:
        palette.append((0, 0, 0))
    pixels = _rle8_rows(indices, width, height)
    palette_bytes = b"".join(bytes((b, g, r, 0)) for r, g, b in palette[:256])
    offset = 54 + len(palette_bytes)
    file_header = b"BM" + struct.pack("<IHHI", offset + len(pixels), 0, 0, offset)
    info_header = struct.pack("<IiiHHIIiiII", 40, width, height, 1, 8, 1, len(pixels), 0, 0, 256, 0)
    return file_header + info_header + palette_bytes + pixels


def is_rle8_bmp(path: Path) -> bool:
    with path.open("rb") as handle:
        header = handle.read(34)
    if len(header) < 34 or header[:2] != b"BM":
        return False
    bits = struct.unpack_from("<H", header, 28)[0]
    compression = struct.unpack_from("<I", header, 30)[0]
    return bits == 8 and compression == 1


def compact_tree(directory: Path = ASSET_DIR, force: bool = False) -> dict[str, int]:
    files = sorted(directory.rglob("*.bmp"))
    before = after = converted = skipped = 0
    for path in files:
        original_size = path.stat().st_size
        before += original_size
        if not force and is_rle8_bmp(path):
            skipped += 1
            after += original_size
            continue
        image = Image.open(path)
        image.load()
        data = encode_rle8_bmp(image)
        path.write_bytes(data)
        after += len(data)
        converted += 1
    return {"files": len(files), "converted": converted, "skipped": skipped, "before": before, "after": after}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true", help="re-encode BMPs already stored as RLE8")
    args = parser.parse_args()
    started = time.time()
    stats = compact_tree(force=args.force)
    print(f"BMP files: {stats['files']}  converted: {stats['converted']}  skipped: {stats['skipped']}")
    print(f"BMP bytes: {stats['before'] / 1048576:.2f} MB -> {stats['after'] / 1048576:.2f} MB "
          f"({stats['after'] / max(1, stats['before']) * 100:.1f}%) in {time.time() - started:.1f}s")


if __name__ == "__main__":
    main()
