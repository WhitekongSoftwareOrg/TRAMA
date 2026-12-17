"""One selectable Textual option per catalog entry, in either layout."""
from itertools import zip_longest
import re

from rich.cells import cell_len
from rich.segment import Segment
from rich.style import Style
from rich.text import Text
from textual.reactive import reactive
from textual.strip import Strip
from textual.widgets import OptionList
from textual.widgets.option_list import Option


class SpecList(OptionList):
    opened = reactive(None)
    table_width = 0
    wide_threshold = 76

    def __init__(self, *, id):
        super().__init__(id=id)
        self.spinners = {}

    @property
    def field_widths(self):
        # Two cells for the reading and keyboard marks, two between columns.
        other = (18, 13, 20)
        return (self.table_width - 2 - 6 - sum(other), *other)

    def on_resize(self):
        if self.app.project and self.scrollable_content_region.width != self.table_width:
            self.app.render_spec_table(self.app.current)
        self.scroll_to_highlight()

    def refresh_spinners(self):
        for index, (offset, _) in self.spinners.items():
            if index in self._index_to_line:
                self.refresh_line(self._index_to_line[index] + offset)

    def render_line(self, y):
        strip = super().render_line(y)
        # Overlay the changing cells without invalidating the option layout.
        line = self.scroll_offset.y + y
        if line >= len(self._lines):
            return strip
        index, offset = self._lines[line]
        spinner = self.spinners.get(index)
        if spinner and spinner[0] == offset and spinner[1] < strip.cell_length:
            x = spinner[1]
            frame = self.app.frames[self.app.spin_index]
            style = next(iter(strip.crop(x, x + 1))).style
            strip = Strip.join([strip.crop(0, x), Strip([Segment(frame, style)]), strip.crop(x + 1)])
        if offset:
            return strip
        opened = self.options[index].id == self.opened
        cursor = self.has_focus and index == self.highlighted
        if not (opened or cursor):
            return strip
        marks = ("▌" if opened else "") + ("›" if cursor else "")
        style = next(iter(strip)).style + Style(color=self.app.tones["accent"], bold=True)
        return Strip.join([Strip([Segment(marks.ljust(2), style)]), strip.crop(2)])

    def layout_header(self, populated):
        self.spinners.clear()
        self.table_width = self.scrollable_content_region.width or 25
        wide = populated and self.table_width >= self.wide_threshold
        self.app.w("spec-header").display = wide
        if wide:
            labels = ("Especificación", "Estado", "Tareas", "Git")
            header = self.columns([Text(self.app.tr(label), "bold") for label in labels])
            header.append("\n" + "─" * self.table_width)
            self.app.change("spec-header", header)

    def columns(self, fields):
        widths = self.field_widths
        cells = [field.wrap(self.app.console, width) for field, width in zip(fields, widths)]
        lines = []
        for parts in zip_longest(*cells, fillvalue=Text()):
            line = Text("  ")
            for part, width in zip(parts[:-1], widths):
                line.append(part).append(" " * (width - part.cell_len + 2))
            lines.append(line.append(parts[-1]))
        return Text("\n").join(lines)

    def compose_row(self, index, item, status, git, working):
        wide = self.table_width >= self.wide_threshold
        width = self.field_widths[0] if wide else max(1, self.table_width - 2)
        # Prefer complete words in slugs and nested capability paths.
        parts = [""]
        for word in re.split(r"(?<=[-/])", item.title):
            if parts[-1] and cell_len(parts[-1] + word) > width:
                parts.append("")
            parts[-1] += word
        title = Text("\n".join(parts), "bold")
        # Keep the warning symbol together with its message when the PR wraps.
        git_width = self.field_widths[-1] if wide else width
        if " ⚠ " in git.plain and cell_len(git.plain.rsplit("\n", 1)[-1]) > git_width:
            git.plain = git.plain.replace(" ⚠ ", "\n⚠ ")
        count = Text(style=self.app.tones["muted"])
        if item.tasks:
            done, total = item.done, len(item.tasks)
            if wide:
                filled = 5 * done // total
                count.append("▰" * filled + "▱" * (5 - filled) + " ")
            count.append(f"{done}/{total}")
        if wide:
            if working:
                self.spinners[index] = (0, width + 4)
            return self.columns([title, status, count, git])

        lines = list(title.wrap(self.app.console, width))
        if working:
            self.spinners[index] = (len(lines), 2)
        lines.extend(status.wrap(self.app.console, width))
        if count:
            if status.cell_len + count.cell_len >= width:
                lines.append(Text())
            lines[-1].append(" " * max(0, width - lines[-1].cell_len - count.cell_len)).append(count)
        lines.extend(git.wrap(self.app.console, width))
        return Text("\n").join(Text("  ").append(line) for line in lines)

    def set_rows(self, keys, rows, opened):
        cursor = self.highlighted_option.id if self.highlighted_option else None
        options = []
        for key, row in zip(keys, rows):
            if options:
                options.append(None)  # Native divider, without a navigation stop.
            options.append(Option(row, id=key))
        self.set_options(options)
        if rows:
            target = cursor if cursor in keys and self.opened == opened else opened
            self.highlighted = keys.index(target) if target in keys else 0
            self.scroll_to_highlight()
