"""Dense terminal graphics for the exposed parts of the dashboard."""
from base64 import b64encode
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import lru_cache
from fcntl import ioctl
import os
import re
import secrets
import select
import struct
import sys
import termios
import time
import tty
import zlib

from textual.geometry import Region


def window_size():
    return struct.unpack("HHHH", ioctl(sys.__stdout__, termios.TIOCGWINSZ, bytes(8)))


def detect():
    """Ask the terminal before Textual takes over input. Never guess from TERM."""
    if (not sys.stdin.isatty() or not sys.stdout.isatty() or os.getenv("TRAMA_ART") == "text"
            or os.getenv("TMUX") or os.getenv("STY") or os.getenv("TERM") == "dumb"):
        return None
    try:
        if not all(window_size()):
            return None
        fd = sys.stdin.fileno()
        if select.select([fd], [], [], 0)[0]:
            return None  # Do not consume typeahead.
        original = termios.tcgetattr(fd)
        reply = bytearray()
        try:
            tty.setcbreak(fd, termios.TCSANOW)
            # Kitty graphics query followed by primary device attributes (SIXEL = 4).
            sys.stdout.write("\x1b_Ga=q,i=31,s=1,v=1,f=24;AAAA\x1b\\\x1b[c")
            sys.stdout.flush()
            end = time.monotonic() + 0.12
            while len(reply) < 1024 and select.select([fd], [], [], max(0, end-time.monotonic()))[0]:
                part = os.read(fd, 256)
                if not part:
                    break
                reply.extend(part)
                if re.search(rb"\x1b\[\?[0-9;]+c", reply) or time.monotonic() >= end:
                    break
        finally:
            termios.tcsetattr(fd, termios.TCSANOW, original)
    except (OSError, termios.error, ValueError):
        return None
    attributes = re.search(rb"\x1b\[\?([0-9;]+)c", reply)
    if attributes and b"4" in attributes[1].split(b";"):
        return DotArt("sixel")
    if b"\x1b_Gi=31;OK" in reply:
        return DotArt("kitty")
    return None


def cell_size(size):
    try:
        rows, cols, width, height = window_size()
    except OSError:
        return None
    if not cols or not rows or size != (cols, rows):
        return None
    w, h = width // cols, height // rows
    if w >= 6 and h >= 12 and width * height <= 10_000_000:
        return w, h
    return None


def margins(area, card):
    """Exclude the entire interactive card, including its borders."""
    if not area.contains_region(card) or not card:
        return ()
    top, rest = area.split_horizontal(card.y - area.y)
    middle, bottom = rest.split_horizontal(card.height)
    left, rest = middle.split_vertical(card.x - area.x)
    _, right = rest.split_vertical(card.width)
    return tuple(part for part in (top, left, right, bottom) if part)


@lru_cache(maxsize=4)
def lattice(width, height):
    from PIL import Image
    # One blank pixel between 2 × 2 dots.
    line = (bytes((255, 255, 0)) * ((width + 2) // 3))[:width]
    return Image.frombytes("L", (width, height), (line + line + bytes(width)) * ((height + 2) // 3))


def dot_grid(meta, pixels, frame, size):
    from PIL import Image
    n = meta["w"] * meta["h"]
    indices = bytes(pixels[frame*n:(frame+1)*n].tolist())
    source = Image.frombytes("P", (meta["w"], meta["h"]), indices)
    source.putpalette(bytes(v for color in meta["colors"] for v in color))
    # Interpolate the light, then stamp crisp points on the denser grid.
    grid = tuple((length+2)//3 for length in size)
    return source.convert("RGB").resize(grid, Image.Resampling.BILINEAR)


_GAPS = re.compile(b"[?]{4,}")


@lru_cache(maxsize=4096)
def gap(length):
    return b"!%d?" % length


@lru_cache(maxsize=256)
def plane(index, bits):
    # A SIXEL byte describes six vertical pixels of one color, starting at '?'.
    table = bytearray(b"?" * 256)
    table[index] += bits
    return bytes(table)


def sixel(tile, width, height, background):
    """Emit two rows of dots per sixel band without scanning full-size RGB pixels."""
    from PIL import Image, ImageColor
    indexed = tile.quantize(colors=48, method=Image.Quantize.FASTOCTREE)
    palette = indexed.getpalette()
    data = bytearray(b'\x1bP0;1;0q"1;1;%d;%d' % (width, height))
    colors = [ImageColor.getrgb(background)] + [palette[i:i+3] for i in range(0, len(palette), 3)]
    for index, (r,g,b) in enumerate(colors):
        data.extend(b"#%d;2;%d;%d;%d" % (index, round(r/2.55), round(g/2.55), round(b/2.55)))
    pixels = indexed.tobytes()
    columns = indexed.width
    for y in range(0, height, 6):
        if y:
            data.extend(b"-")
        mask = (1 << min(6, height-y)) - 1
        data.extend(b"#0!%d%c" % (width, 63+mask))
        # Bits 0–1 and 3–4 light two dots. 2 and 5 stay dark.
        for row, bits in ((y//3, 0b000011), (y//3+1, 0b011000)):
            if not bits & mask:
                break
            line = pixels[row*columns:(row+1)*columns]
            extended = bytearray([255]) * (3*columns)
            extended[::3] = extended[1::3] = line
            for index in set(line):
                band = extended[:width].translate(plane(index, bits & mask)).rstrip(b"?")
                data.extend(b"$#%d" % (index+1))
                data.extend(_GAPS.sub(lambda m: gap(m.end()-m.start()), band))
    data.extend(b"\x1b\\")
    return data.decode("ascii")


def sixel_frame(image):
    """The thin card outline needs individual pixels instead of the dot lattice."""
    from PIL import Image
    indexed = image.quantize(colors=24, method=Image.Quantize.FASTOCTREE)
    palette = indexed.getpalette()
    w, h = image.size
    data = bytearray(b'\x1bP0;1;0q"1;1;%d;%d' % (w, h))
    for i in range(0, len(palette), 3):
        data.extend(b"#%d;2;%d;%d;%d" % (i//3, *(round(c/2.55) for c in palette[i:i+3])))
    pixels = indexed.tobytes()
    for y in range(0, h, 6):
        if y:
            data.extend(b"-")
        bands = {}
        for j in range(min(6, h-y)):
            bit = 1 << j
            for x, color in enumerate(pixels[(y+j)*w:(y+j+1)*w]):
                if color not in bands:
                    bands[color] = bytearray(b"?" * w)
                bands[color][x] += bit
        for color, line in bands.items():
            data.extend(b"$#%d" % color)
            data.extend(_GAPS.sub(lambda m: gap(m.end()-m.start()), line.rstrip(b"?")))
    return data.decode("ascii") + "\x1b\\"


def card_frame(grid, layout):
    """Paint only the reserved border cells. The scene continues outside the curve."""
    from PIL import Image, ImageDraw
    card, area = layout.card, layout.area
    w, h = layout.cell
    width, height = card.width*w, card.height*h
    for rect in margins(card, card.shrink((1,1,1,1))):
        x, y = (rect.x-area.x)*w//3, (rect.y-area.y)*h//3
        size = rw, rh = rect.width*w, rect.height*h
        dots = grid.crop((x,y,x+(rw+2)//3,y+(rh+2)//3))
        dots = dots.resize((dots.width*3,dots.height*3), Image.Resampling.NEAREST)
        ground = Image.new("RGB", size, layout.background)
        art = Image.composite(dots.crop((0,0,rw,rh)), ground, lattice(rw,rh))
        dx, dy = (rect.x-card.x)*w, (rect.y-card.y)*h
        box = (-dx, -dy, width-1-dx, height-1-dy)
        mask = Image.new("L", size)
        ImageDraw.Draw(mask).rounded_rectangle(box, radius=h, fill=184)
        image = Image.composite(ground, art, mask)
        ImageDraw.Draw(image).rounded_rectangle(box, radius=h, outline=layout.outline)
        yield rect, image


def kitty(image, image_id):
    data = b64encode(zlib.compress(image.tobytes(), 1)).decode("ascii")
    header = f"a=T,i={image_id},f=24,s={image.width},v={image.height},o=z,C=1,"
    chunks = []
    for offset in range(0, len(data), 4096):
        more = int(offset+4096 < len(data))
        chunks.append(f"\x1b_G{header}q=2,m={more};{data[offset:offset+4096]}\x1b\\")
        header = ""
    return "".join(chunks)


@dataclass(frozen=True)
class Layout:
    area: Region
    card: Region
    cell: tuple
    background: str
    outline: str = ""


def encode(protocol, first_id, layout, meta, pixels, frame):
    area, (w,h) = layout.area, layout.cell
    grid = dot_grid(meta, pixels, frame, (area.width*w, area.height*h))
    parts = []
    for index, rect in enumerate(margins(area, layout.card)):
        x, y = (rect.x-area.x)*w//3, (rect.y-area.y)*h//3
        width, height = rect.width*w, rect.height*h
        tile = grid.crop((x, y, x+(width+2)//3, y+(height+2)//3))
        if protocol == "sixel":
            data = sixel(tile, width, height, layout.background)
        else:
            from PIL import Image
            dots = tile.resize((tile.width*3, tile.height*3), Image.Resampling.NEAREST)
            ground = Image.new("RGB", (width, height), layout.background)
            image = Image.composite(dots.crop((0,0,width,height)), ground, lattice(width, height))
            data = kitty(image, first_id+index)
        parts.append(f"\x1b[{rect.y+1};{rect.x+1}H" + data)
    if layout.outline and area.contains_region(layout.card) and min(layout.card.size) > 2:
        for rect, image in card_frame(grid, layout):
            data = sixel_frame(image) if protocol == "sixel" else kitty(image, first_id+len(parts))
            parts.append(f"\x1b[{rect.y+1};{rect.x+1}H" + data)
    return "".join(parts)


class DotArt:
    """Precompute one frame ahead. Never block keyboard handling on encoding."""

    def __init__(self, protocol):
        self.protocol = protocol
        self.first_id = secrets.randbelow(2**31) + 1
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="trama-art")
        self.next = self.key = self.ready = None
        self.placed = False

    def prepare(self, layout, path, frame, meta, pixels):
        if not layout or self.next:
            return
        self.key = (layout, path, frame)
        self.next = self.pool.submit(encode, self.protocol, self.first_id, layout, meta, pixels, frame)

    def advance(self, layout, path, frame):
        if self.next and not self.next.done():
            return False
        self.ready = None
        if self.next and self.key == (layout, path, frame):
            self.ready = (layout, self.next.result())
        self.next = None
        return True

    def clear(self, driver):
        if self.placed:
            driver.write("".join(f"\x1b_Ga=d,d=I,i={i},q=2;\x1b\\" for i in range(self.first_id,self.first_id+8)))
            self.placed = False

    def paint(self, driver, layout, repaint):
        if not layout or not self.ready or self.ready[0] != layout:
            self.clear(driver)
        elif repaint:
            self.clear(driver)
            driver.write("\x1b7" + self.ready[1] + "\x1b8")
            self.placed = self.protocol == "kitty"

    def close(self):
        self.pool.shutdown(wait=False, cancel_futures=True)
