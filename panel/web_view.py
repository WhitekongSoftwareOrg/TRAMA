"""Translate Textual's visible strips and input events, without a second App."""
import asyncio
from functools import lru_cache
import json
import re

from textual import events
from textual.keys import _character_to_key


@lru_cache(maxsize=4096)
def colors(style):
    if not style:
        return None, None, 0
    fg, bg = (c.get_truecolor().hex if c else None for c in (style.color, style.bgcolor))
    if style.reverse:
        fg, bg = bg or "#101018", fg or "#eeeeee"
    flags = bool(style.bold) + 2 * bool(style.italic) + 4 * bool(style.underline) + 8 * bool(style.dim)
    return fg, bg, flags


def row(strip):
    return [(s.text, s.cell_length, *colors(s.style)) for s in strip if not s.control and s.text]


async def paint(app, ws, dirty):
    # A single dirty bit per client. After backpressure, compare the live
    # compositor with the last *sent* frame, never with an intermediate one.
    previous = []
    geometry = None
    cursor = None
    while True:
        await dirty.wait()
        await asyncio.sleep(.035)
        dirty.clear()
        if not app.web.url:
            return
        size = app.size
        current = app.screen._compositor.render_strips()
        if len(current) != size.height:
            continue
        if size != geometry:
            previous = []
        changed = {i: row(line) for i, line in enumerate(current)
                   if i >= len(previous) or line != previous[i]}
        if changed or cursor != app.cursor_position or size != geometry:
            cursor = app.cursor_position
            await ws.send(json.dumps(dict(size=size, cursor=cursor, rows=changed)))
            previous, geometry = current, size


MOUSE = {"down": events.MouseDown, "up": events.MouseUp, "move": events.MouseMove,
         "wheelUp": events.MouseScrollUp, "wheelDown": events.MouseScrollDown}
SPECIAL = re.compile(r"enter|escape|tab|backspace|delete|insert|home|end|pageup|pagedown|left|right|up|down|f(?:[1-9]|1[0-2])")


def forward(app, data):
    if not isinstance(data, dict):
        return
    mods = [name for name in ("ctrl", "alt", "shift") if data.get(name) is True]
    key = data.get("key")
    mouse = data.get("mouse")
    if isinstance(key, str):
        char = None
        if len(key) == 1 and key.isprintable():
            if "ctrl" not in mods and "alt" not in mods:
                char = key
                mods = []
            key = _character_to_key(key if char else key.lower())
        elif not SPECIAL.fullmatch(key):
            return
        event = events.Key("+".join([*mods, key]), char)
        event.web = True
    elif isinstance(mouse, str) and mouse in MOUSE:
        if data.get("size") != list(app.size):
            return
        x, y = data.get("x"), data.get("y")
        if type(x) is not int or type(y) is not int or not app.size.contains(x, y):
            return
        event = MOUSE[mouse](None, x, y, 0, 0, int(mouse in ("down", "up") or data.get("held") is True),
                             "shift" in mods, "alt" in mods, "ctrl" in mods)
    else:
        return
    app.post_message(event)
