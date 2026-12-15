"""Punto de entrada GTK4 / Libadwaita para El Analista."""

from __future__ import annotations

import sys
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk

from analista_inicio import APP_ICON, APP_ID
from analista_inicio.i18n import tr
from analista_inicio.ui.window import MainWindow


class AnalistaInicioApp(Adw.Application):
    """Aplicación principal Libadwaita."""

    def __init__(self) -> None:
        super().__init__(
            application_id=APP_ID,
            flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE,
        )
        self._demo = False
        self.add_main_option(
            "demo",
            ord("d"),
            GLib.OptionFlags.NONE,
            GLib.OptionArg.NONE,
            tr("Start in demo mode with simulated Fedora data"),
            None,
        )

    def do_startup(self) -> None:
        Adw.Application.do_startup(self)
        css_path = Path(__file__).resolve().parent.parent / "style.css"
        display = Gdk.Display.get_default()
        if display is not None:
            if css_path.exists():
                provider = Gtk.CssProvider()
                provider.load_from_string(css_path.read_text(encoding="utf-8"))
                Gtk.StyleContext.add_provider_for_display(
                    display,
                    provider,
                    Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
                )
            icons_dir = Path(__file__).resolve().parent.parent / "icons"
            if icons_dir.exists():
                icon_theme = Gtk.IconTheme.get_for_display(display)
                icon_theme.add_search_path(str(icons_dir))
        Gtk.Window.set_default_icon_name(APP_ICON)

    def do_command_line(self, command_line: Gio.ApplicationCommandLine) -> int:
        options = command_line.get_options_dict()
        self._demo = options.contains("demo")
        self.activate()
        return 0

    def do_activate(self) -> None:
        win = self.get_active_window()
        if win is None:
            win = MainWindow(self, demo=self._demo)
        win.present()


def main(argv: list[str] | None = None) -> int:
    """Lanza la aplicación GTK4."""
    app = AnalistaInicioApp()
    return app.run(argv if argv is not None else sys.argv)
