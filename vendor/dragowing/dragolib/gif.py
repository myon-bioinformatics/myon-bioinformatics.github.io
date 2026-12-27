"""Pure-stdlib GIF89a encoder and animated series rasterizer for DRAgoWing."""

from __future__ import annotations

import math
import struct

# Default 16-color palette (4-bit color depth, LZW min_code_size=4)
_PALETTE: tuple[tuple[int, int, int], ...] = (
    (15, 23, 42),     # 0: #0f172a background
    (30, 41, 59),     # 1: #1e293b grid/panel
    (71, 85, 105),    # 2: #475569 axes/zero-line
    (226, 232, 240),  # 3: #e2e8f0 marker/text
    (56, 189, 248),   # 4: #38bdf8 cyan
    (251, 191, 36),   # 5: #fbbf24 amber
    (52, 211, 153),   # 6: #34d399 emerald
    (248, 113, 113),  # 7: #f87171 red
    (167, 139, 250),  # 8: #a78bfa violet
    (148, 163, 184),  # 9: #94a3b8 muted
    (255, 255, 255),  # 10: #ffffff white
    (0, 0, 0),        # 11: #000000 black
    (14, 165, 233),   # 12: #0ea5e9 sky
    (245, 158, 11),   # 13: #f59e0b orange
    (16, 185, 129),   # 14: #10b981 green
    (239, 68, 68),    # 15: #ef4444 crimson
)

_COLOR_NAMES = {"cyan": 4, "amber": 5, "yellow": 5, "emerald": 6, "green": 6, "red": 7, "violet": 8, "purple": 8}


def color_hex(color) -> str:
    """A GIF colour as #rrggbb: #RGB, #RRGGBB or one of the palette names. Anything else is refused, never replaced."""
    text = color.lower() if isinstance(color, str) else ""
    if text in _COLOR_NAMES:
        return "#%02x%02x%02x" % _PALETTE[_COLOR_NAMES[text]]
    digits = text[1:]
    if text[:1] != "#" or len(digits) not in (3, 6) or any(c not in "0123456789abcdef" for c in digits):
        raise ValueError("GIF color must be #RGB, #RRGGBB or one of " + ", ".join(sorted(_COLOR_NAMES)))
    return "#" + (digits if len(digits) == 6 else "".join(c * 2 for c in digits))


def _color_index(color, palette: list) -> int:
    """The palette index of a colour, appended after the 16 base colours when it is not one of them."""
    text = color_hex(color)
    rgb = tuple(int(text[i:i + 2], 16) for i in (1, 3, 5))
    if rgb not in palette:
        if len(palette) == 256:
            raise ValueError("a GIF holds at most 256 colors")
        palette.append(rgb)
    return palette.index(rgb)


def _lzw_encode(pixels: bytes, min_code_size: int = 4) -> bytes:
    clear_code = 1 << min_code_size
    eoi_code = clear_code + 1

    out = bytearray()
    bit_buf = 0
    bit_count = 0

    def write_code(code: int, width: int) -> None:
        nonlocal bit_buf, bit_count
        bit_buf |= code << bit_count
        bit_count += width
        while bit_count >= 8:
            out.append(bit_buf & 0xFF)
            bit_buf >>= 8
            bit_count -= 8

    code_size = min_code_size + 1
    next_code = eoi_code + 1
    table: dict[tuple[int, int], int] = {}

    write_code(clear_code, code_size)
    prefix = pixels[0]
    for b in pixels[1:]:
        key = (prefix, b)
        if key in table:
            prefix = table[key]
        else:
            write_code(prefix, code_size)
            if next_code < 4096:
                table[key] = next_code
                if next_code == (1 << code_size) and code_size < 12:
                    code_size += 1
                next_code += 1
            else:
                write_code(clear_code, code_size)
                table.clear()
                code_size = min_code_size + 1
                next_code = eoi_code + 1
            prefix = b
    write_code(prefix, code_size)
    write_code(eoi_code, code_size)
    if bit_count > 0:
        out.append(bit_buf & 0xFF)

    return bytes([min_code_size]) + _sub_blocks(out)


def _sub_blocks(out: bytes | bytearray) -> bytes:
    """GIF data sub-blocks, shared by image data and comment extensions."""
    blocks = bytearray()
    for i in range(0, len(out), 255):
        chunk = out[i : i + 255]
        blocks.append(len(chunk))
        blocks.extend(chunk)
    blocks.append(0)
    return bytes(blocks)


def _validate_delay_cs(delay_cs: int) -> None:
    if type(delay_cs) is not int or delay_cs < 1 or delay_cs > 65535:
        raise ValueError("delay_cs must be an integer in 1..65535")


def _changed_rect(frame: bytes, prev: bytes, width: int, height: int) -> tuple[int, int, int, int]:
    """The rectangle (x0, y0, x1, y1) holding every pixel that differs from the previous frame; 1x1 when none do."""
    rows = [y for y in range(height) if frame[y * width:(y + 1) * width] != prev[y * width:(y + 1) * width]]
    if not rows:
        return 0, 0, 1, 1
    x0, x1 = width, 0
    for y in rows:
        a, b = frame[y * width:(y + 1) * width], prev[y * width:(y + 1) * width]
        x0 = min(x0, next(x for x in range(width) if a[x] != b[x]))
        x1 = max(x1, next(x for x in range(width - 1, -1, -1) if a[x] != b[x]) + 1)
    return x0, rows[0], x1, rows[-1] + 1


def encode_gif(
    frames: list[bytes],
    *,
    width: int,
    height: int,
    delay_cs: int | list[int] = 8,
    loop: int = 0,
    comment: bytes = b"",
    palette: tuple[tuple[int, int, int], ...] = _PALETTE,
    scale: int = 1,
    diff: bool = False,
) -> bytes:
    """Encode indexed pixel frames into a looping GIF89a (frames are drawn over the previous one).

    ``palette`` is 2..256 RGB triples (DRAgoWing's 16 colours by default); every pixel is an index into it. The
    global colour table has 2**bits entries (bits = max(2, bit length of the last index)), padded with black.
    ``delay_cs`` is one delay or one per frame (1/100 s). ``scale`` draws each pixel as a scale x scale block, and
    ``diff`` stores only the rectangle that changed since the previous frame (a 1x1 patch when nothing did).
    """
    if type(width) is not int or type(height) is not int or type(scale) is not int or scale < 1 \
            or not (1 <= width * scale <= 4096 and 1 <= height * scale <= 4096):
        raise ValueError("width and height (times scale) must be integers in 1..4096")
    if not frames or len(frames) > 10000:
        raise ValueError("frames must contain 1..10000 frames")
    delays = [delay_cs] * len(frames) if type(delay_cs) is int else list(delay_cs)
    if len(delays) != len(frames):
        raise ValueError("one delay per frame")
    for delay in delays:
        _validate_delay_cs(delay)
    if type(loop) is not int or loop < 0 or loop > 65535:
        raise ValueError("loop must be an integer in 0..65535")
    if not 2 <= len(palette) <= 256 or any(len(c) != 3 or any(type(v) is not int or not 0 <= v <= 255 for v in c)
                                         for c in palette):
        raise ValueError("palette must hold 2..256 RGB triples of integers in 0..255")

    expected_len = width * height
    top = len(palette) - 1
    for idx, frame in enumerate(frames):
        if not isinstance(frame, (bytes, bytearray)) or len(frame) != expected_len:
            raise ValueError(f"frame {idx} length must equal width * height")
        if max(frame) > top:
            raise ValueError(f"frame {idx} pixel index exceeds {top}")

    bits = max(2, top.bit_length())
    buf = bytearray(b"GIF89a")
    # Logical Screen Descriptor: global colour table of 2**bits colours (16 colours: 1 011 0 011 = 0xB3)
    buf.extend(struct.pack("<HHBBB", width * scale, height * scale, 0x80 | (bits - 1) << 4 | (bits - 1), 0, 0))
    for r, g, b in (*palette, *[(0, 0, 0)] * ((1 << bits) - len(palette))):
        buf.extend((r, g, b))

    if comment:
        buf.extend(b"\x21\xfe")
        buf.extend(_sub_blocks(comment))

    # Netscape 2.0 Application Extension for looping
    buf.extend(b"\x21\xFF\x0BNETSCAPE2.0\x03\x01")
    buf.extend(struct.pack("<H", loop))
    buf.append(0)

    prev = None
    for frame, delay in zip(frames, delays):
        frame = bytes(frame)
        x0, y0, x1, y1 = (0, 0, width, height) if prev is None or not diff else _changed_rect(frame, prev, width, height)
        rows = [frame[y * width + x0:y * width + x1] for y in range(y0, y1)]
        if scale > 1:
            rows = [line for row in rows for line in [bytes(c for c in row for _ in range(scale))] * scale]
        # Graphic Control Extension (delay in 1/100 s, do not dispose)
        buf.extend(b"\x21\xF9\x04\x04")
        buf.extend(struct.pack("<HBB", delay, 0, 0))
        # Image Descriptor
        buf.extend(struct.pack("<BHHHHB", 0x2C, x0 * scale, y0 * scale, (x1 - x0) * scale, (y1 - y0) * scale, 0))
        buf.extend(_lzw_encode(b"".join(rows), bits))
        prev = frame

    buf.append(0x3B)
    return bytes(buf)


def _lzw_decode(data: bytes, min_code_size: int, count: int) -> bytes:
    if not 2 <= min_code_size <= 8:
        raise ValueError("bad GIF LZW minimum code size")
    clear, eoi = 1 << min_code_size, (1 << min_code_size) + 1
    size, offset, bit_buf, bit_count = min_code_size + 1, 0, 0, 0
    out = bytearray()
    table: list[bytes] = []
    prev = None

    def reset():
        nonlocal table, size, prev
        table = [bytes([i]) for i in range(clear)] + [b"", b""]
        size, prev = min_code_size + 1, None

    reset()
    first = True
    while True:
        while bit_count < size and offset < len(data):
            bit_buf |= data[offset] << bit_count
            bit_count += 8
            offset += 1
        # The existing encoder may finish at a width transition using the
        # previous width for EOI. Preserve those bytes at an exact byte boundary.
        if bit_count < size:
            if (len(out) == count and size > min_code_size + 1
                    and len(table) == (1 << (size - 1))
                    and bit_count == size - 1 and bit_buf == eoi):
                return bytes(out)
            raise ValueError("missing GIF LZW end code")
        code = bit_buf & ((1 << size) - 1)
        bit_buf >>= size
        bit_count -= size
        if first and code != clear:
            raise ValueError("missing GIF LZW clear code")
        first = False
        if code == clear:
            reset()
            continue
        if code == eoi:
            if len(out) != count or offset != len(data) or bit_buf:
                raise ValueError("GIF frame size or end padding mismatch")
            return bytes(out)
        if code < len(table):
            entry = table[code]
        elif prev is not None and code == len(table) and len(table) < 4096:
            entry = prev + prev[:1]
        else:
            raise ValueError("bad LZW code")
        if len(out) + len(entry) > count:
            raise ValueError("GIF frame size mismatch")
        if prev is not None and len(table) < 4096:
            table.append(prev + entry[:1])
        out += entry
        prev = entry
        if len(table) == (1 << size) and size < 12:
            size += 1


def read_gif(data: bytes, *, max_decoded_bytes: int = 256 * 1024 * 1024) -> dict:
    """Check this module's GIF89a output as composited palette indices.

    Supports global palettes and non-interlaced, opaque frames retained on
    the canvas; not a general GIF renderer. The caller can explicitly raise
    the decoded-frame byte budget for larger trusted animations.
    """
    if type(max_decoded_bytes) is not int or max_decoded_bytes < 1:
        raise ValueError("max_decoded_bytes must be a positive integer")
    if len(data) < 13 or data[:6] != b"GIF89a":
        raise ValueError("bad GIF header")
    w, h, flags = struct.unpack("<HHB", data[6:11])
    if not (1 <= w <= 4096 and 1 <= h <= 4096):
        raise ValueError("GIF dimensions outside 1..4096")
    frame_size = w * h
    if frame_size > max_decoded_bytes:
        raise ValueError("GIF decoded frame budget exceeded")
    if not flags & 0x80:
        raise ValueError("GIF requires a global color table")
    colors = 2 << (flags & 7)
    pos = 13 + 3 * colors
    if pos > len(data) or data[11] >= colors:
        raise ValueError("bad GIF global color table")
    canvas = bytearray(frame_size)
    frames = []

    def sub_blocks(start: int, *, collect: bool = False):
        body = bytearray()
        while start < len(data):
            n = data[start]
            start += 1
            if not n:
                return start, body
            if start + n > len(data):
                break
            if collect:
                body.extend(data[start:start + n])
            start += n
        raise ValueError("truncated GIF sub-block")

    while pos < len(data):
        b = data[pos]
        if b == 0x3B:
            if not frames or pos + 1 != len(data):
                raise ValueError("bad GIF trailer")
            return {"width": w, "height": h, "frames": frames}
        if b == 0x21:  # extension
            if pos + 2 > len(data):
                raise ValueError("truncated GIF extension")
            label = data[pos + 1]
            if label == 0xF9:
                if pos + 8 > len(data) or data[pos + 2] != 4 or data[pos + 7]:
                    raise ValueError("bad GIF graphic control")
                # Only disposal 0 (unspecified) and 1 (retain), no transparency.
                if data[pos + 3] & ~0x04:
                    raise ValueError("unsupported GIF graphic control")
            elif label not in (0xFF, 0xFE):
                raise ValueError("unsupported GIF extension")
            pos, _ = sub_blocks(pos + 2)
            continue
        if b != 0x2C:
            raise ValueError(f"unexpected block 0x{b:02x}")
        if pos + 11 > len(data):
            raise ValueError("truncated GIF image descriptor")
        x, y, fw, fh, image_flags = struct.unpack("<HHHHB", data[pos + 1:pos + 10])
        if not fw or not fh or x + fw > w or y + fh > h:
            raise ValueError("GIF rectangle outside screen")
        if image_flags & 0xC0:
            raise ValueError("unsupported GIF local palette or interlace")
        if not frames and (x, y, fw, fh) != (0, 0, w, h):
            raise ValueError("GIF first frame must fill screen")
        if len(frames) >= 10000 or (len(frames) + 1) * frame_size > max_decoded_bytes:
            raise ValueError("GIF decoded frame budget exceeded")
        min_size = data[pos + 10]
        pos, body = sub_blocks(pos + 11, collect=True)
        pix = _lzw_decode(body, min_size, fw * fh)
        if max(pix) >= colors:
            raise ValueError("GIF pixel index outside palette")
        for r in range(fh):
            canvas[(y + r) * w + x:(y + r) * w + x + fw] = pix[r * fw:(r + 1) * fw]
        frames.append(bytes(canvas))
    raise ValueError("missing GIF trailer")


def _draw_line(buf: bytearray, width: int, height: int, x0: int, y0: int, x1: int, y1: int, color: int) -> None:
    dx = abs(x1 - x0)
    dy = -abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx + dy
    while True:
        for oy in (0, 1):
            px, py = x0, y0 + oy
            if 0 <= px < width and 0 <= py < height:
                buf[py * width + px] = color
        if x0 == x1 and y0 == y1:
            break
        e2 = 2 * err
        if e2 >= dy:
            err += dy
            x0 += sx
        if e2 <= dx:
            err += dx
            y0 += sy


def _draw_dot(buf: bytearray, width: int, height: int, cx: int, cy: int, radius: int, color: int) -> None:
    r2 = radius * radius
    for dy in range(-radius, radius + 1):
        for dx in range(-radius, radius + 1):
            if dx * dx + dy * dy <= r2:
                px, py = cx + dx, cy + dy
                if 0 <= px < width and 0 <= py < height:
                    buf[py * width + px] = color


def _prepare_series(series, *, width, height, frames, delay_cs, smear=False):
    """Validate the GIF contract without allocating or rendering any frames."""
    _validate_delay_cs(delay_cs)
    if type(smear) is not bool:
        raise ValueError("smear must be a boolean")
    if not isinstance(series, (list, tuple)) or not series:
        raise ValueError("at least one series is required")
    if type(frames) is not int or not (2 <= frames <= 120):
        raise ValueError("frames must be an integer in 2..120")
    if type(width) is not int or type(height) is not int or not (80 <= width <= 800 and 60 <= height <= 600):
        raise ValueError("width must be 80..800 and height must be 60..600")

    parsed = []
    all_x: list[float] = []
    all_y: list[float] = []
    default_colors = (5, 6, 4, 7, 8)
    palette = list(_PALETTE)
    for idx, entry in enumerate(series):
        if not isinstance(entry, dict) or "x" not in entry or "y" not in entry:
            raise ValueError("each series entry must have x and y")
        xs = [float(v) for v in entry["x"]]
        ys = [float(v) for v in entry["y"]]
        if len(xs) != len(ys) or len(xs) < 2:
            raise ValueError("each series must have aligned x and y with >= 2 points")
        if not all(math.isfinite(v) for v in xs + ys):
            raise ValueError("series coordinates must be finite")
        color = (_color_index(entry["color"], palette) if "color" in entry
                 else default_colors[idx % len(default_colors)])
        parsed.append((xs, ys, color))
        all_x.extend(xs)
        all_y.extend(ys)

    x_min, x_max = min(all_x), max(all_x)
    y_min, y_max = min(all_y), max(all_y)
    if x_max == x_min:
        x_max = x_min + 1.0
    if y_max == y_min:
        y_max = y_min + 1.0
    if not all(math.isfinite(span) and span > 0 for span in
               (x_max - x_min, y_max - y_min)):
        raise ValueError("series coordinate ranges must have finite positive spans")
    return parsed, x_min, x_max, y_min, y_max, tuple(palette)


def _prepare_highlights(highlights, parsed):
    """Validate display-only references to actual series vertices."""
    if highlights is None:
        return []
    if not isinstance(highlights, (list, tuple)) or len(highlights) > 64:
        raise ValueError("highlights must contain at most 64 records")
    out = []
    seen = set()
    for mark in highlights:
        if not isinstance(mark, dict) or set(mark) != {"series", "point", "style", "label"}:
            raise ValueError("highlight requires series, point, style and label")
        series, point, style, label = (mark[k] for k in ("series", "point", "style", "label"))
        if type(series) is not int or not 0 <= series < len(parsed):
            raise ValueError("highlight series index out of range")
        if type(point) is not int or not 0 <= point < len(parsed[series][0]):
            raise ValueError("highlight point index out of range")
        if style not in ("ring", "box"):
            raise ValueError("highlight style must be ring or box")
        if not isinstance(label, str) or not label.strip() or len(label) > 120 or not label.isprintable():
            raise ValueError("highlight label must be 1..120 printable characters")
        if (series, point) in seen:
            raise ValueError("duplicate highlight vertex")
        seen.add((series, point))
        out.append(dict(mark))
    return out


def _draw_highlight(buf, width, height, x, y, style):
    # Shape, not series color, encodes emphasis. Never fill or erase the vertex.
    if style == "box":
        corners = [(x - 7, y - 7), (x + 7, y - 7), (x + 7, y + 7), (x - 7, y + 7)]
        for a, b in zip(corners, corners[1:] + corners[:1]):
            _draw_line(buf, width, height, *a, *b, 10)
    else:
        for dy in range(-8, 9):
            for dx in range(-8, 9):
                if 36 <= dx * dx + dy * dy <= 64 and 0 <= x + dx < width and 0 <= y + dy < height:
                    buf[(y + dy) * width + x + dx] = 10


def series_gif_bytes(
    series: list[dict],
    *,
    width: int = 360,
    height: int = 200,
    frames: int = 24,
    delay_cs: int = 8,
    smear: bool = False,
    highlights=None,
) -> bytes:
    """Rasterize progressive trajectories; highlight only reached source vertices."""
    parsed, x_min, x_max, y_min, y_max, palette = _prepare_series(
        series, width=width, height=height, frames=frames, delay_cs=delay_cs, smear=smear,
    )
    marks = _prepare_highlights(highlights, parsed)
    pad = 16
    plot_w = width - 2 * pad
    plot_h = height - 2 * pad

    def to_px(x: float, y: float) -> tuple[int, int]:
        px = pad + int(round(((x - x_min) / (x_max - x_min)) * plot_w))
        py = pad + int(round(((y_max - y) / (y_max - y_min)) * plot_h))
        return px, py

    # Pre-render static background (border + optional y=0 axis)
    bg = bytearray(width * height)
    _draw_line(bg, width, height, pad, pad, width - pad, pad, 1)
    _draw_line(bg, width, height, pad, height - pad, width - pad, height - pad, 1)
    _draw_line(bg, width, height, pad, pad, pad, height - pad, 2)
    if y_min <= 0.0 <= y_max:
        _, zy = to_px(x_min, 0.0)
        for px in range(pad, width - pad, 6):
            bg[zy * width + px] = 2

    # Project the existing trajectory once; every frame uses the same vertices.
    projected = [([to_px(x, y) for x, y in zip(xs, ys)], color)
                 for xs, ys, color in parsed]
    gif_frames: list[bytes] = []
    for f_idx in range(1, frames + 1):
        frac = f_idx / frames
        prev_frac = (f_idx - 1) / frames
        frame = bytearray(bg)
        limits = []
        for points, color in projected:
            limit = max(1, int(round(frac * (len(points) - 1))))
            limits.append(limit)
            for i in range(limit):
                _draw_line(frame, width, height, *points[i], *points[i + 1], color)
            mx, my = points[limit]
            if smear:
                # Match the actual previous rendered limit (the first frame
                # starts at vertex zero). Repeated limits must not smear.
                prev_limit = 0 if f_idx == 1 else max(
                    1, int(round(prev_frac * (len(points) - 1))),
                )
                lengths = [math.dist(points[i], points[i + 1])
                           for i in range(prev_limit, limit)]
                distance = sum(lengths)
                if distance >= 3:
                    for t, radius, trail_color in ((0.25, 2, 9), (0.5, 3, color), (0.75, 3, color)):
                        # Sample cumulative screen-space distance, not the
                        # chord between tips. Zero-length edges consume none.
                        remaining = distance * t
                        for i, length in enumerate(lengths, start=prev_limit):
                            if length and remaining <= length:
                                x0, y0 = points[i]
                                x1, y1 = points[i + 1]
                                part = remaining / length
                                sx = int(round(x0 + (x1 - x0) * part))
                                sy = int(round(y0 + (y1 - y0) * part))
                                _draw_dot(frame, width, height, sx, sy, radius, trail_color)
                                break
                            remaining -= length
                    _draw_dot(frame, width, height, mx, my, 4, color)
                    _draw_dot(frame, width, height, mx, my, 2, 10)
                    continue
            _draw_dot(frame, width, height, mx, my, 4, color)
        for mark in marks:
            i, j = mark["series"], mark["point"]
            if j <= limits[i]:
                _draw_highlight(frame, width, height, *projected[i][0][j], mark["style"])
        gif_frames.append(bytes(frame))

    return encode_gif(gif_frames, width=width, height=height, delay_cs=delay_cs, loop=0, palette=palette)


def _prepare_chain(frames, *, width, height, delay_cs, smear=False, color="#38bdf8"):
    """Validate an articulated chain frame sequence without allocating pixel buffers."""
    _validate_delay_cs(delay_cs)
    if type(smear) is not bool:
        raise ValueError("smear must be a boolean")
    if type(width) is not int or type(height) is not int or not (80 <= width <= 800 and 60 <= height <= 600):
        raise ValueError("width must be 80..800 and height must be 60..600")
    if not isinstance(frames, (list, tuple)) or not (2 <= len(frames) <= 240):
        raise ValueError("frames must contain 2..240 chain steps")

    parsed_frames: list[list[tuple[float, float]]] = []
    all_x: list[float] = []
    all_y: list[float] = []
    steps = []
    for index, entry in enumerate(frames):
        step = entry.get("step", index) if isinstance(entry, dict) else index
        if type(step) is not int or step < 0 or (steps and step <= steps[-1]):
            raise ValueError("chain steps must be increasing non-negative integers")
        steps.append(step)
        nodes = entry.get("nodes") if isinstance(entry, dict) else entry
        if not isinstance(nodes, (list, tuple)) or len(nodes) < 2:
            raise ValueError("each chain frame must have >= 2 (x, y) nodes")
        if parsed_frames and len(nodes) != len(parsed_frames[0]):
            raise ValueError("a chain must keep the same node count")
        pts: list[tuple[float, float]] = []
        for pt in nodes:
            if not isinstance(pt, (list, tuple)) or len(pt) != 2:
                raise ValueError("each chain node must be (x, y)")
            if any(type(v) not in (int, float) for v in pt):
                raise ValueError("chain coordinates must be numbers")
            x, y = float(pt[0]), float(pt[1])
            if not (math.isfinite(x) and math.isfinite(y)):
                raise ValueError("chain coordinates must be finite")
            pts.append((x, y))
            all_x.append(x)
            all_y.append(y)
        parsed_frames.append(pts)

    x_min, x_max = min(all_x), max(all_x)
    y_min, y_max = min(all_y), max(all_y)
    if not (math.isfinite(x_max - x_min) and math.isfinite(y_max - y_min)):
        raise ValueError("chain coordinate span must be finite")
    palette = list(_PALETTE)
    color_idx = _color_index(color, palette)
    return parsed_frames, steps, x_min, x_max, y_min, y_max, color_idx, tuple(palette)


def chain_gif_bytes(
    frames: list[dict | list],
    *,
    width: int = 360,
    height: int = 200,
    delay_cs: int = 8,
    smear: bool = False,
    color: str = "#38bdf8",
    comment: bytes = b"",
) -> bytes:
    """Rasterize articulated link-chain / snake-block frames into a looping GIF89a."""
    parsed_frames, _, x_min, x_max, y_min, y_max, color_idx, palette = _prepare_chain(
        frames, width=width, height=height, delay_cs=delay_cs, smear=smear, color=color,
    )
    pad = 20
    plot_w = width - 2 * pad
    plot_h = height - 2 * pad
    x_span, y_span = x_max - x_min, y_max - y_min
    span = max(x_span, y_span)
    # Fit the nonzero spans without padding a flat axis in data units.
    unit = span or 1.0
    x_extent, y_extent = x_span / unit, y_span / unit
    magnification = 1.0 / max(x_extent / plot_w, y_extent / plot_h) if span else 1.0

    def to_px(x: float, y: float) -> tuple[int, int]:
        relative_x = (x - x_min) / unit - 0.5 * x_extent
        relative_y = (y - y_min) / unit - 0.5 * y_extent
        px = int(round(width * 0.5 + relative_x * magnification))
        py = int(round(height * 0.5 - relative_y * magnification))
        return px, py

    bg = bytearray(width * height)
    _draw_line(bg, width, height, pad // 2, pad // 2, width - pad // 2, pad // 2, 1)
    _draw_line(bg, width, height, pad // 2, height - pad // 2, width - pad // 2, height - pad // 2, 1)
    _draw_line(bg, width, height, pad // 2, pad // 2, pad // 2, height - pad // 2, 2)

    gif_frames: list[bytes] = []
    for f_idx, pts in enumerate(parsed_frames):
        frame = bytearray(bg)
        if smear and f_idx > 0:
            prev = parsed_frames[f_idx - 1]
            for i in range(len(prev) - 1):
                x0, y0 = to_px(*prev[i])
                x1, y1 = to_px(*prev[i + 1])
                _draw_line(frame, width, height, x0, y0, x1, y1, 9)
            for nx, ny in prev:
                px, py = to_px(nx, ny)
                _draw_dot(frame, width, height, px, py, 2, 9)

        for i in range(len(pts) - 1):
            x0, y0 = to_px(*pts[i])
            x1, y1 = to_px(*pts[i + 1])
            _draw_line(frame, width, height, x0, y0, x1, y1, color_idx)
        for k, (nx, ny) in enumerate(pts):
            px, py = to_px(nx, ny)
            _draw_dot(frame, width, height, px, py, 5 if k == 0 else 4, color_idx)
            if k == 0:
                _draw_dot(frame, width, height, px, py, 2, 10)
        gif_frames.append(bytes(frame))

    return encode_gif(gif_frames, width=width, height=height, delay_cs=delay_cs, loop=0, comment=comment,
                      palette=palette)
