import os
import sys
from pathlib import Path

if sys.argv[1:2] == ["agent"]:
    from .agent_cli import main
    raise SystemExit(main(sys.argv[2:]))

from .preferences import Preferences, open_font
from .app import Trama
from .dot_art import detect

home = Path(os.getenv("XDG_DATA_HOME", Path.home() / ".local/share")) / "trama"
prefs = Preferences.load(home)
desktop = sys.argv[1:] == ["--desktop"]
if desktop or not os.getenv("TRAMA_FONT_ACTIVE"):
    if open_font(prefs.font, prefs.font_size, desktop=desktop):
        raise SystemExit
    if desktop:
        raise SystemExit("Trama necesita una terminal gráfica compatible.")

# Use the selected palette even in a shell that disables colors for command output.
# Keep the original environment for the agents launched inside the UI.
no_color = os.environ.pop("NO_COLOR", None)
try:
    app = Trama()
finally:
    if no_color is not None:
        os.environ["NO_COLOR"] = no_color
app.graphics = detect()
try:
    app.run()
finally:
    if app.graphics:
        app.graphics.close()
