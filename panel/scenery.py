"""Offline playback of the bas3line/ascii scenes. See scenes/LICENSE."""
from array import array
from functools import lru_cache
import gzip
import json
from pathlib import Path
import sys

from rich.color import Color
from rich.segment import Segment
from rich.style import Style
from textual.containers import Vertical, Horizontal, Center
from textual.widgets import OptionList, Static
from textual.strip import Strip
from textual.widget import Widget

from .dot_art import Layout, cell_size


ART = Path(__file__).with_name("scenes")
SCENES = sorted(ART.glob("*.gz"))


@lru_cache(maxsize=2)
def load_scene(path):
    header, data = gzip.decompress(path.read_bytes()).split(b"\n", 1)
    meta = json.loads(header)
    pixels = array("H", data)
    if sys.byteorder != "little":
        pixels.byteswap()
    return meta, pixels


@lru_cache(maxsize=4)
def palette(path, background):
    meta, _ = load_scene(path)
    base = tuple(bytes.fromhex(background[1:]))
    light = sum(base) > 400
    result = []
    for rgb in meta["colors"]:
        r, g, b = rgb
        level = (r*2 + g*4 + b + max(rgb)*3) // 10
        # A subdued ground carries the gradient even where the dots are sparse.
        ground = [round(.48*c + .52*v) for c,v in zip(base,rgb)]
        ink = [round(1.02*v + 3) for v in rgb]
        if light:
            ground = [round(.65*c + .35*v) for c,v in zip(base,rgb)]
            ink = [round(.25*c + .75*v) for c,v in zip(base,rgb)]
        result.append((level, hex_color(ink), hex_color(ground)))
    return result


def hex_color(rgb):
    return "#" + "".join(f"{min(255, v):02x}" for v in rgb)


@lru_cache(maxsize=16384)
def cell(mask, ink, ground):
    return Segment(chr(0x2800 + mask) if mask else " ", Style(color=ink, bgcolor=ground))


@lru_cache(maxsize=4)
def samples(size, source, step):
    # When upscaling, let adjacent cells share samples at their edges.
    # Repeating pixels *within* a cell would turn single dots into blocks.
    if size * step > source:
        return [round(i * (source - step) / max(1, size-1)) + j
                for i in range(size) for j in range(step)]
    return [int((x + .5) * source / (size * step)) for x in range(size * step)]


# Unicode braille dots, in row order from top left to bottom right.
DOTS = (1, 8, 2, 16, 4, 32, 64, 128)
SHADES = (0, 1, 33, 161, 165, 181, 189, 253, 255)


def microcell(dots):
    # Split each group at the local contrast midpoint. Keep bright pinpoints
    # (lamps, stars) and dark edges even in scenes with similar overall tones.
    ordered = sorted(dots)
    darkest, brightest = ordered[0], ordered[-1]
    lo, hi = darkest[0], brightest[0]
    if hi - lo < 14:
        mask = SHADES[min(8, (hi+lo)//34)]
    else:
        mid = (hi + lo) // 2
        mask = sum(bit for bit, dot in zip(DOTS, dots) if dot[0] > mid)
    return cell(mask, brightest[1], ordered[2][2])


class Scenery(Widget):
    """Only the artwork uses subcells. Text and controls keep their normal size."""

    repaint_art = False

    def graphics_layout(self):
        if not self.app.at_home or len(self.app.screen_stack) != 1 or not self.is_mounted:
            return None
        cell = cell_size(self.app.size)
        if not cell or not self.size:
            return None
        if any(widget.display for widget in self.screen.query("Tooltip, Toast")):
            return None
        return Layout(self.region, self.app.w("library").region, cell, self.app.tones["ink"], self.app.tones["line"])

    def render_lines(self, crop):
        self.repaint_art = True
        return super().render_lines(crop)

    def start_playback(self):
        self.choose(SCENES.index(ART / "night-coast.gz"))
        self.set_interval(.25, self.advance)

    def choose(self, index):
        self.scene = index % len(SCENES)
        self.path = SCENES[self.scene]
        self.meta, self.pixels = load_scene(self.path)
        self.frame = 0
        self.rows = {}
        self.refresh()
        self.update_credit()

    def on_resize(self):
        if hasattr(self, "path"):
            self.update_credit()
            if self.app.graphics:
                self.prepare_frame(self.graphics_layout())

    def update_credit(self):
        name = self.path.stem.replace("-", " ")
        credit = "github.com/bas3line/ascii"
        if self.size.width >= len(name) + len(credit) + 7:
            credit = name + "  ·  " + credit
        self.app.w("credit").update(credit)

    def next_frame(self):
        if self.frame + 1 == self.meta["frames"]:
            return SCENES[(self.scene+1) % len(SCENES)], 0
        return self.path, self.frame+1

    def prepare_frame(self, layout):
        if layout:
            path, frame = self.next_frame()
            self.app.graphics.prepare(layout, path, frame, *load_scene(path))

    def advance(self):
        if not self.app.at_home:
            return
        graphics = self.app.graphics
        if graphics:
            layout = self.graphics_layout()
            try:
                if not graphics.advance(layout, *self.next_frame()):
                    return
            except (OSError, ValueError, RuntimeError, ImportError) as exc:
                self.log.warning(f"Using character art: {exc}")
                graphics.clear(self.app._driver)
                graphics.close()
                graphics = self.app.graphics = None
        self.frame += 1
        if self.frame >= self.meta["frames"]:
            self.choose(self.scene + 1)
        if graphics:
            self.prepare_frame(layout)
        self.refresh()

    def row(self, y):
        # The card and the scene sample the very same frame and coordinates.
        key = self.frame, self.size, self.app.tones["ink"]
        if key != getattr(self, "row_key", None):
            self.row_key = key
            self.rows.clear()
        if y not in self.rows:
            self.rows[y] = self.make_row(y)
        return self.rows[y]

    def render_line(self, y):
        if not hasattr(self, "meta"):
            return Strip.blank(self.size.width)
        return Strip(self.row(y), self.size.width)

    def make_row(self, y):
        width, height = self.size
        cols, rows = self.meta["w"], self.meta["h"]
        xs = samples(width, cols, 2)
        ys = samples(height, rows, 4)[y*4:y*4+4]
        colors = palette(self.path, self.app.tones["ink"])
        pixels = self.pixels
        a, b, c, d = [(self.frame * rows + row) * cols for row in ys]
        output = []
        for x, z in zip(xs[::2], xs[1::2]):
            output.append(microcell((colors[pixels[a+x]], colors[pixels[a+z]],
                                     colors[pixels[b+x]], colors[pixels[b+z]],
                                     colors[pixels[c+x]], colors[pixels[c+z]],
                                     colors[pixels[d+x]], colors[pixels[d+z]])))
        return output


@lru_cache(maxsize=8192)
def mix(base, art, percent):
    return Color.from_rgb(*((a * (100-percent) + b * percent) // 100
                            for a,b in zip(base.get_truecolor(), art.get_truecolor())))


@lru_cache(maxsize=16384)
def surface(style, dot, strength):
    base = style.bgcolor
    bg = mix(base, dot.style.bgcolor, strength)
    fg = mix(base, dot.style.color, strength) if dot.text != " " else None
    return Segment(dot.text, style + Style(color=fg, bgcolor=bg))


def composite(strip, dots, x, strength):
    # Rich styles include OptionList's mouse hit data. Preserve them as well
    # as the full foreground of text, borders, combining marks and wide glyphs.
    output = []
    for segment in strip:
        text, style, control = segment
        if strength == 29 and text in ("╭", "╮", "╰", "╯") and style and x < len(dots):
            output.append(Segment(text, style + Style(bgcolor=dots[x].style.bgcolor)))
            x += 1
            continue
        if control or not style or not style.bgcolor or " " not in text:
            output.append(segment)
            x += segment.cell_length
            continue
        # Treat complete graphemes as Rich does, including joined emoji.
        # Only the padding lets the art through, never the gap between words.
        label = text.strip(" ")
        if label:
            left = len(text) - len(text.lstrip(" "))
            output.extend(surface(style, dot, strength) for dot in dots[x:x+left])
            caption = Segment(label, style)
            output.append(caption)
            x += left + caption.cell_length
            right = len(text) - left - len(label)
        else:
            right = len(text)
        output.extend(surface(style, dot, strength) for dot in dots[x:x+right])
        x += right
    return Strip(output, strip.cell_length)


class Glass:
    """Composite only the dashboard against its sibling scene, after styling."""
    transmission = 29

    def render_lines(self, crop):
        lines = super().render_lines(crop)
        scene = self.app.scenery
        x, y = self.region.offset + crop.offset - scene.region.offset
        if not hasattr(scene, "meta") or x < 0 or y < 0 or (
                x + crop.width > scene.size.width or y + len(lines) > scene.size.height):
            return lines
        return [composite(line, scene.row(y+i), x, self.transmission)
                for i, line in enumerate(lines)]


class GlassColumn(Glass, Vertical):
    pass


class GlassRow(Glass, Horizontal):
    pass


class GlassCenter(Glass, Center):
    pass


class GlassLabel(Glass, Static):
    transmission = 22


class GlassList(Glass, OptionList):
    transmission = 14
