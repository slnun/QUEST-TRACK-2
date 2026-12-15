"""art/sheet.png (2x2 그림 네 장)을 잘라 frames/1.png ~ 4.png 로 저장한다.

Pillow 없이 Python 기본 기능(zlib, struct)만 쓴다.
PNG 는 손실 없는 형식이라 픽셀을 그대로 옮기므로 화질은 원본과 같다.

순서: 1 = 왼쪽 위(웃음), 2 = 오른쪽 위(왼손 타자),
      3 = 왼쪽 아래(오른손 타자), 4 = 오른쪽 아래(잠자기)

네 장은 모두 같은 크기로 자른다. 네 칸에서 그림이 있는 곳을 모두 덮는
상자 하나를 구해 네 칸에 똑같이 쓰므로, 그림을 바꿔 보여 줄 때 펫이 들썩이지 않는다.
"""

import struct
import zlib
from pathlib import Path

HERE = Path(__file__).parent
SHEET = HERE / "art" / "sheet.png"
OUT = HERE / "frames"
MARGIN = 8  # 그림 둘레에 남길 투명한 여백(픽셀)
# 원본 배경에 눈에 안 보이는 옅은 점(알파 1~16)이 흩어져 있어서,
# "그림이 있는 곳"을 찾을 때는 알파가 이 값보다 큰 픽셀만 그림으로 본다.
# 픽셀 값 자체는 바꾸지 않는다.
ALPHA_MIN = 16


def read_png(path):
    """8비트 RGBA PNG 를 읽어 (가로, 세로, 줄 목록) 을 돌려준다. 줄 하나는 bytes."""
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("PNG 파일이 아니야")
    pos, idat = 8, b""
    while pos < len(data):
        length, kind = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + length]
        if kind == b"IHDR":
            w, h, depth, color, _, _, interlace = struct.unpack(">IIBBBBB", body)
            if (depth, color, interlace) != (8, 6, 0):
                raise ValueError("8비트 RGBA, 인터레이스 없는 PNG 만 읽을 수 있어")
        elif kind == b"IDAT":
            idat += body
        elif kind == b"IEND":
            break
        pos += 12 + length

    raw = zlib.decompress(idat)
    bpp, stride = 4, w * 4
    rows, prev = [], bytearray(stride)
    for y in range(h):
        start = y * (stride + 1)
        ftype = raw[start]
        line = bytearray(raw[start + 1:start + 1 + stride])
        for i in range(stride):
            a = line[i - bpp] if i >= bpp else 0
            b = prev[i]
            c = prev[i - bpp] if i >= bpp else 0
            if ftype == 1:
                line[i] = (line[i] + a) & 255
            elif ftype == 2:
                line[i] = (line[i] + b) & 255
            elif ftype == 3:
                line[i] = (line[i] + (a + b) // 2) & 255
            elif ftype == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pred = a if pa <= pb and pa <= pc else (b if pb <= pc else c)
                line[i] = (line[i] + pred) & 255
        rows.append(bytes(line))
        prev = line
    return w, h, rows


def write_png(path, w, h, rows):
    """줄 목록을 8비트 RGBA PNG 로 저장한다."""
    def chunk(kind, body):
        return (struct.pack(">I", len(body)) + kind + body
                + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF))

    raw = b"".join(b"\x00" + r for r in rows)
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    path.write_bytes(png)


def content_box(rows, x0, y0, x1, y1):
    """(x0,y0)~(x1,y1) 칸 안에서 투명하지 않은 픽셀을 모두 덮는 상자. 칸 기준 좌표."""
    left, top, right, bottom = None, None, None, None
    for y in range(y0, y1):
        row = rows[y]
        for x in range(x0, x1):
            if row[x * 4 + 3] > ALPHA_MIN:
                if left is None or x < left: left = x
                if right is None or x > right: right = x
                if top is None: top = y
                bottom = y
    return left - x0, top - y0, right - x0 + 1, bottom - y0 + 1


def main():
    w, h, rows = read_png(SHEET)
    half_w, half_h = w // 2, h // 2
    cells = [(0, 0), (half_w, 0), (0, half_h), (half_w, half_h)]  # 1, 2, 3, 4

    # 가운데 경계선 위에 그림이 걸쳐 있으면 자르면 안 되므로 먼저 확인
    for y in range(h):
        if rows[y][half_w * 4 + 3] > ALPHA_MIN:
            raise ValueError(f"세로 가운데 선(x={half_w})에 그림이 걸쳐 있어")
    if any(rows[half_h][x * 4 + 3] > ALPHA_MIN for x in range(w)):
        raise ValueError(f"가로 가운데 선(y={half_h})에 그림이 걸쳐 있어")

    # 네 칸 모두를 덮는 공통 상자
    boxes = [content_box(rows, cx, cy, cx + half_w, cy + half_h) for cx, cy in cells]
    left = max(0, min(b[0] for b in boxes) - MARGIN)
    top = max(0, min(b[1] for b in boxes) - MARGIN)
    right = min(half_w, max(b[2] for b in boxes) + MARGIN)
    bottom = min(half_h, max(b[3] for b in boxes) + MARGIN)

    OUT.mkdir(exist_ok=True)
    for n, (cx, cy) in enumerate(cells, start=1):
        x0, x1 = (cx + left) * 4, (cx + right) * 4
        part = [rows[y][x0:x1] for y in range(cy + top, cy + bottom)]
        write_png(OUT / f"{n}.png", right - left, bottom - top, part)
        print(f"frames/{n}.png  {right - left}x{bottom - top}")


if __name__ == "__main__":
    main()
