"""Read the original LF2 v2.0a installer for numeric/geometry metadata.

This tool never copies original pixels or audio into the reskin. It exposes
resource names, bitmap dimensions and encoded game records for analysis.
"""
from __future__ import annotations

import bz2
import struct
import zlib
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Entry:
    name: str
    offset: int
    compressed_size: int
    decoded_size: int
    method: int


class Lf2Archive:
    def __init__(self, installer: str | Path):
        self.path = Path(installer)
        self.bytes = self.path.read_bytes()
        self._load()

    def _load(self) -> None:
        b = self.bytes
        pe = struct.unpack_from("<I", b, 0x3C)[0]
        n = struct.unpack_from("<H", b, pe + 6)[0]
        opt = struct.unpack_from("<H", b, pe + 20)[0]
        s = pe + 24 + opt
        overlay = 0
        for i in range(n):
            o = struct.unpack_from("<I", b, s + i * 40 + 20)[0]
            size = struct.unpack_from("<I", b, s + i * 40 + 16)[0]
            overlay = max(overlay, o + size)
        if b[overlay:overlay + 6] != b"wwgT)H":
            raise ValueError("not the supported LF2 v2.0a installer")
        cursor = overlay + 6
        table = None
        payload = None
        payload_size = None
        while cursor < len(b):
            rec_id, flags, size = struct.unpack_from("<HHI", b, cursor)
            body = cursor + 8
            if rec_id == 0x7F7F:
                payload = body + 4
                payload_size = struct.unpack_from("<I", b, body)[0]
                break
            if rec_id == 0x143A:
                expected = struct.unpack_from("<I", b, body)[0]
                method = b[body + 4]
                raw = b[body + 5:body + size]
                table = zlib.decompress(raw) if method == 1 else bz2.decompress(raw) if method == 2 else raw[1:]
                if len(table) != expected:
                    raise ValueError("file table size mismatch")
            cursor = body + size
        if table is None or payload is None:
            raise ValueError("missing installer payload or file table")
        count = struct.unpack_from("<I", table, 0)[0]
        cursor = 4
        self.entries: dict[str, Entry] = {}
        for _ in range(count):
            size = struct.unpack_from("<H", table, cursor)[0]
            rec = table[cursor:cursor + size]
            kind = struct.unpack_from("<H", rec, 2)[0]
            if kind == 0:
                off, comp, dec = struct.unpack_from("<I", rec, 6)[0], struct.unpack_from("<I", rec, 10)[0], struct.unpack_from("<I", rec, 18)[0]
                name = rec[62:].split(b"\0", 1)[0].decode("ascii", "replace").replace("\\", "/").lower()
                self.entries[name] = Entry(name, off, comp, dec, 0)
            cursor += size
        self.payload = payload
        self.payload_size = payload_size

    def read(self, name: str) -> bytes:
        entry = self.entries[name.lower().replace("\\", "/")]
        method = self.bytes[self.payload + entry.offset]
        raw = self.bytes[self.payload + entry.offset + 1:self.payload + entry.offset + entry.compressed_size]
        if method == 0:
            data = raw
        elif method == 1:
            data = zlib.decompress(raw)
        elif method == 2:
            data = bz2.decompress(raw)
        else:
            raise ValueError(f"unknown compression method {method}")
        if len(data) != entry.decoded_size:
            raise ValueError(f"size mismatch for {name}")
        return data

    def raw_location(self, name: str) -> tuple[int, int, int]:
        """Return payload offset, compressed size and method for streamed analysis."""
        entry = self.entries[name.lower()]
        return self.payload + entry.offset + 1, entry.compressed_size - 1, self.bytes[self.payload + entry.offset]


def decode_character_record(raw: bytes) -> str:
    """Mirror base/game/catalog.lua's numeric record decoder."""
    key = b"SiuHungIsAGoodBearBecauseHeIsVeryGood"
    if len(raw) < 123:
        raise ValueError("truncated record")
    return bytes((raw[i] - key[i % len(key)]) & 0xFF for i in range(123, len(raw))).decode("latin1")


def dib_size(dib: bytes) -> tuple[int, int, int]:
    """Width, height, bits-per-pixel from a BITMAPINFOHEADER DIB."""
    if len(dib) < 20 or struct.unpack_from("<I", dib, 0)[0] != 40:
        raise ValueError("not a BITMAPINFOHEADER")
    w = struct.unpack_from("<i", dib, 4)[0]
    hraw = struct.unpack_from("<I", dib, 8)[0]
    h = hraw if hraw < 0x80000000 else (0x100000000 - hraw)
    return w, h, struct.unpack_from("<H", dib, 14)[0]


def bmp_size(bmp: bytes) -> tuple[int, int, int, int]:
    """Width, height, bpp, compression from a BMP file."""
    if bmp[:2] != b"BM":
        raise ValueError("not a BMP")
    dib = bmp[14:]
    w, h, bits = dib_size(dib)
    return w, h, bits, struct.unpack_from("<I", dib, 16)[0]


def pe_bitmap_resources(exe: bytes):
    """Yield (name, raw DIB bytes) for RT_BITMAP resources in a PE32 executable."""
    pe = struct.unpack_from("<I", exe, 0x3C)[0]
    if exe[pe:pe + 4] != b"PE\0\0":
        raise ValueError("not a PE executable")
    opt_size = struct.unpack_from("<H", exe, pe + 20)[0]
    section_count = struct.unpack_from("<H", exe, pe + 6)[0]
    sections_off = pe + 24 + opt_size
    image_base = struct.unpack_from("<I", exe, pe + 24 + 28)[0]
    resource_rva, resource_size = struct.unpack_from("<II", exe, pe + 24 + 112)

    def rva_to_offset(rva: int, size: int) -> int:
        for index in range(section_count):
            so = sections_off + index * 40
            virtual = struct.unpack_from("<I", exe, so + 12)[0]
            raw_size = struct.unpack_from("<I", exe, so + 16)[0]
            raw_ptr = struct.unpack_from("<I", exe, so + 20)[0]
            if rva >= virtual and rva - virtual <= raw_size and size <= raw_size - (rva - virtual):
                return raw_ptr + rva - virtual
        raise ValueError("RVA outside backed PE sections")

    root = rva_to_offset(resource_rva, resource_size)

    def entries(directory: int):
        # directory is an offset relative to resource root
        d = root + directory
        named, ids = struct.unpack_from("<HH", exe, d + 12)
        total = named + ids
        for index in range(total):
            key, target = struct.unpack_from("<II", exe, d + 16 + index * 8)
            if target & 0x80000000:
                yield key, target & 0x7FFFFFFF

    # Type 2 = RT_BITMAP
    type_dir = None
    for key, target in entries(0):
        if key == 2:
            type_dir = target
            break
    if type_dir is None:
        return
    for key, target in entries(type_dir):
        if not (key & 0x80000000):
            continue
        name_off = key & 0x7FFFFFFF
        d = root + name_off
        length = struct.unpack_from("<H", exe, d)[0]
        name = exe[d + 2:d + 2 + length * 2].decode("utf-16le", "replace")
        # The pinned executable has a single language entry per name. Its leaf target is a
        # direct data-entry offset (no directory high bit).
        lang_dir = root + target
        data_target = struct.unpack_from("<I", exe, lang_dir + 16 + 4)[0]
        if data_target & 0x80000000:
            raise ValueError("expected a resource data entry")
        data_entry = root + data_target
        data_rva, data_size = struct.unpack_from("<II", exe, data_entry)
        file_off = rva_to_offset(data_rva, data_size)
        yield name, exe[file_off:file_off + data_size]
