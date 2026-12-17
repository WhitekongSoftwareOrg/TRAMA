"""Desktop clipboard integration for fields, documents and embedded terminals."""
import asyncio
import os
import shutil
import subprocess

from textual import events
from textual.actions import SkipAction
from textual.widgets import Input, TextArea

from .attachments import read_clipboard
from .widgets import Console, Folder


def write_clipboard(text):
    """Use stdin to avoid exposing copied data in the process list."""
    if os.getenv("WAYLAND_DISPLAY") and shutil.which("wl-copy"):
        args = ["wl-copy", "--type", "text/plain;charset=utf-8"]
    elif os.getenv("DISPLAY") and shutil.which("xclip"):
        args = ["xclip", "-selection", "clipboard", "-in"]
    else:
        return False
    try:
        # Both tools fork a clipboard owner. Do not pipe its output back to us.
        subprocess.run(args, input=text.encode(), check=True, timeout=2,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except (OSError, subprocess.SubprocessError):
        return False


class Clipboard:
    def copy_to_clipboard(self, text):
        if not text:
            return
        if self.is_headless or not write_clipboard(text):
            # Textual retains a local copy and sends OSC 52 on supporting terminals.
            super().copy_to_clipboard(text)
        else:
            self._clipboard = text
        self.notify(self.tr("Texto copiado"), timeout=1.5)

    def action_copy_selection(self):
        field = self.focused
        text = field.selected_text if isinstance(field, (Input, TextArea)) else ""
        text = text or self.screen.get_selected_text()
        if not text:
            # Ctrl+C must still reach a running shell or CLI as an interrupt.
            raise SkipAction()
        self.copy_to_clipboard(text)
        self.screen.clear_selection()

    def action_select_field(self):
        if isinstance(self.focused, (Input, TextArea)):
            self.focused.select_all()
        else:
            raise SkipAction()

    async def action_system_paste(self):
        screen = self.screen
        # The clone dialog and the specification editor have dedicated handlers
        # (single URL, or rich clipboard content including image attachments).
        if hasattr(screen, "action_clipboard"):
            await screen.action_clipboard()
            return
        target = self.focused
        if isinstance(screen, Folder) and not isinstance(target, Input):
            target = screen.query_one(Input)
            target.focus()
            target.select_all()
        if not isinstance(target, (Input, TextArea, Console)) or target.disabled:
            raise SkipAction()
        project = self.project
        session = target.name_id if isinstance(target, Console) else None
        try:
            text, _ = await asyncio.to_thread(read_clipboard, text_only=True)
        except (OSError, ValueError, subprocess.SubprocessError):
            text = ""
        if self.screen is not screen or not target.is_attached or target.disabled:
            return
        if isinstance(target, Console):
            if (self.project != project or self.focused is not target or not target.is_on_screen
                    or not session or target.name_id != session or not self.w("center").display):
                return
            if target is self.terminal and (not self.agent or self.agent.name != session):
                return
        text = text or self.clipboard
        if not text:
            self.notify(self.tr("No se pudo pegar. Para texto prueba Ctrl+Mayús+V."), severity="warning")
            return
        screen.clear_selection()
        if isinstance(target, Console):
            target.paste(text)
            return
        target.focus()
        # A synthetic paste must not bubble to App and get forwarded a second time.
        paste = events.Paste(text)
        paste.stop()
        target.post_message(paste)
