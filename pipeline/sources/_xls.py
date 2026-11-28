"""A minimal reader of the old Excel format (.xls, BIFF8 in an OLE2 compound file), standard library only.

It reads cell values only: shared strings (SST with CONTINUE), LABELSST, LABEL, NUMBER, RK, MULRK and the cached
number of FORMULA cells. `sheet_names(path)` and `read_xls(path, sheet)` mirror pipeline.sources._xlsx.
"""

from __future__ import annotations

import struct
from pathlib import Path

ENDOFCHAIN, FREESECT = 0xFFFFFFFE, 0xFFFFFFFF


def _ole_stream(data: bytes, want: str = "Workbook") -> bytes:
    if data[:8] != b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
        raise ValueError("not an OLE2 compound file")
    ssz = 1 << struct.unpack_from("<H", data, 0x1E)[0]
    mssz = 1 << struct.unpack_from("<H", data, 0x20)[0]
    n_fat, dir_start = struct.unpack_from("<I", data, 0x2C)[0], struct.unpack_from("<I", data, 0x30)[0]
    cutoff = struct.unpack_from("<I", data, 0x38)[0]
    mfat_start, n_mfat = struct.unpack_from("<II", data, 0x3C)
    difat_start, n_difat = struct.unpack_from("<II", data, 0x44)

    def sector(k: int) -> bytes:
        return data[512 + k * ssz: 512 + (k + 1) * ssz]

    fat_secs = list(struct.unpack_from("<109I", data, 0x4C))
    k = difat_start
    for _ in range(n_difat):
        if k in (ENDOFCHAIN, FREESECT):
            break
        vals = struct.unpack(f"<{ssz // 4}I", sector(k))
        fat_secs += vals[:-1]
        k = vals[-1]
    fat_secs = [s for s in fat_secs[:n_fat] if s not in (ENDOFCHAIN, FREESECT)]
    fat = []
    for s in fat_secs:
        fat += struct.unpack(f"<{ssz // 4}I", sector(s))

    def chain(start: int) -> bytes:
        out, k, seen = [], start, set()
        while k not in (ENDOFCHAIN, FREESECT) and k < len(fat) and k not in seen:
            seen.add(k)
            out.append(sector(k))
            k = fat[k]
        return b"".join(out)

    dirs = chain(dir_start)
    entries = []
    for off in range(0, len(dirs), 128):
        e = dirs[off:off + 128]
        nlen = struct.unpack_from("<H", e, 64)[0]
        name = e[:max(0, nlen - 2)].decode("utf-16-le", errors="replace")
        etype = e[66]
        start, size = struct.unpack_from("<II", e, 116)
        entries.append((name, etype, start, size))
    root = next(e for e in entries if e[1] == 5)
    for name, etype, start, size in entries:
        if etype == 2 and name in (want, "Book"):
            if size >= cutoff:
                return chain(start)[:size]
            # A small stream lives in the mini stream (the root entry's chain), indexed by the mini FAT.
            mini = chain(root[2])
            mfat = []
            if n_mfat:
                raw = chain(mfat_start)
                mfat = list(struct.unpack(f"<{len(raw) // 4}I", raw))
            out, k = [], start
            while k not in (ENDOFCHAIN, FREESECT) and k < len(mfat):
                out.append(mini[k * mssz:(k + 1) * mssz])
                k = mfat[k]
            return b"".join(out)[:size]
    raise ValueError(f"no {want} stream")


def _records(wb: bytes):
    pos, n = 0, len(wb)
    while pos + 4 <= n:
        rtype, rlen = struct.unpack_from("<HH", wb, pos)
        yield pos, rtype, wb[pos + 4:pos + 4 + rlen]
        pos += 4 + rlen


def _rk(v: int) -> float:
    if v & 2:
        num = float(v >> 2 if v < 0x80000000 else (v >> 2) - (1 << 30))
    else:
        num = struct.unpack("<d", struct.pack("<Q", (v & 0xFFFFFFFC) << 32))[0]
    return num / 100 if v & 1 else num


def _sst(parts: list[bytes]) -> list[str]:
    """Shared strings from the SST record and its CONTINUE records (a string's characters may run on into the next
    record, which then starts with a new flags byte)."""
    out = []
    count = struct.unpack_from("<I", parts[0], 4)[0]
    k, pos = 0, 8

    def need(nbytes):
        nonlocal k, pos
        if pos + nbytes > len(parts[k]) and pos >= len(parts[k]):
            k, pos = k + 1, 0

    for _ in range(count):
        need(3)
        if k >= len(parts):
            break
        buf = parts[k]
        cch = struct.unpack_from("<H", buf, pos)[0]
        flags = buf[pos + 2]
        pos += 3
        rich = struct.unpack_from("<H", buf, pos)[0] if flags & 8 else 0
        pos += 2 if flags & 8 else 0
        ext = struct.unpack_from("<I", buf, pos)[0] if flags & 4 else 0
        pos += 4 if flags & 4 else 0
        chars, wide = [], flags & 1
        left = cch
        while left > 0:
            buf = parts[k]
            avail = (len(buf) - pos) // (2 if wide else 1)
            if avail <= 0:
                k += 1
                buf = parts[k]
                wide, pos = buf[0] & 1, 1
                continue
            take = min(left, avail)
            if wide:
                chars.append(buf[pos:pos + 2 * take].decode("utf-16-le", errors="replace"))
                pos += 2 * take
            else:
                chars.append(buf[pos:pos + take].decode("latin-1"))
                pos += take
            left -= take
        out.append("".join(chars))
        skip = 4 * rich + ext
        while skip > 0:
            avail = len(parts[k]) - pos
            if avail >= skip:
                pos += skip
                skip = 0
            else:
                skip -= avail
                k, pos = k + 1, 0
    return out


def _short_string(b: bytes, off: int) -> str:
    cch, flags = b[off], b[off + 1]
    raw = b[off + 2: off + 2 + cch * (2 if flags & 1 else 1)]
    return raw.decode("utf-16-le" if flags & 1 else "latin-1", errors="replace")


class _Book:
    def __init__(self, path: str | Path):
        self.wb = _ole_stream(Path(path).read_bytes())
        self.sheets, sst_parts, last = [], [], None
        for pos, rtype, body in _records(self.wb):
            if rtype == 0x85:  # BOUNDSHEET
                self.sheets.append((_short_string(body, 6), struct.unpack_from("<I", body, 0)[0]))
            elif rtype == 0xFC:
                sst_parts = [body]
                last = "sst"
                continue
            elif rtype == 0x3C and last == "sst":
                sst_parts.append(body)
                continue
            last = None
        self.sst = _sst(sst_parts) if sst_parts else []

    def rows(self, sheet: int | str) -> list[list[object]]:
        k = sheet if isinstance(sheet, int) else [n for n, _ in self.sheets].index(sheet)
        start = self.sheets[k][1]
        cells: dict[tuple[int, int], object] = {}
        for pos, rtype, b in _records(self.wb[start:]):
            if rtype == 0x0A:  # EOF of the sheet
                break
            if rtype == 0xFD:
                r, c, _, i = struct.unpack_from("<HHHI", b)
                cells[(r, c)] = self.sst[i] if i < len(self.sst) else None
            elif rtype == 0x203:
                r, c, _, v = struct.unpack_from("<HHHd", b)
                cells[(r, c)] = v
            elif rtype == 0x27E:
                r, c, _, v = struct.unpack_from("<HHHI", b)
                cells[(r, c)] = _rk(v)
            elif rtype == 0xBD:
                r, c0 = struct.unpack_from("<HH", b)
                n = (len(b) - 6) // 6
                for j in range(n):
                    _, v = struct.unpack_from("<HI", b, 4 + 6 * j)
                    cells[(r, c0 + j)] = _rk(v)
            elif rtype == 0x204:
                r, c, _, cch = struct.unpack_from("<HHHH", b)
                flags = b[8]
                raw = b[9:9 + cch * (2 if flags & 1 else 1)]
                cells[(r, c)] = raw.decode("utf-16-le" if flags & 1 else "latin-1", errors="replace")
            elif rtype == 0x06:
                r, c = struct.unpack_from("<HH", b)
                res = b[6:14]
                if res[6:8] != b"\xff\xff":
                    cells[(r, c)] = struct.unpack("<d", res)[0]
        if not cells:
            return []
        nr = max(r for r, _ in cells) + 1
        nc = max(c for _, c in cells) + 1
        out = [[None] * nc for _ in range(nr)]
        for (r, c), v in cells.items():
            out[r][c] = int(v) if isinstance(v, float) and v.is_integer() else v
        return out


def sheet_names(path: str | Path) -> list[str]:
    return [n for n, _ in _Book(path).sheets]


def read_xls(path: str | Path, sheet: int | str = 0) -> list[list[object]]:
    """Rows of one worksheet (by name or index) as lists of values (None for empty cells)."""
    return _Book(path).rows(sheet)
