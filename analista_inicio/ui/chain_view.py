"""Pestaña de visualización de la cadena crítica (`systemd-analyze critical-chain`)."""

from __future__ import annotations

from collections.abc import Callable

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk

from analista_inicio.i18n import tr
from analista_inicio.knowledge_base import classify_unit
from analista_inicio.models import CriticalNode
from analista_inicio.parser import format_duration
from analista_inicio.ui.widgets import make_risk_badge


class ChainView(Gtk.ScrolledWindow):
    """Muestra la cadena crítica que determinó el tiempo real hasta el escritorio."""

    def __init__(self, on_inspect_unit: Callable[[str], None]) -> None:
        super().__init__()
        self._on_inspect_unit = on_inspect_unit
        self.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)

        clamp = Adw.Clamp()
        clamp.set_maximum_size(940)
        clamp.set_margin_top(20)
        clamp.set_margin_bottom(28)
        clamp.set_margin_start(18)
        clamp.set_margin_end(18)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        clamp.set_child(root)
        self.set_child(clamp)

        info_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        info_card.add_css_class("metric-card")
        title = Gtk.Label(label=tr("How to read the critical chain"))
        title.set_xalign(0)
        title.add_css_class("heading")
        desc = Gtk.Label(
            label=tr(
                "Shows only the sequential dependencies that actually blocked boot. @time marks when a unit started; +delta shows how much time it added."
            )
        )
        desc.set_xalign(0)
        desc.set_wrap(True)
        desc.add_css_class("dim-label")
        info_card.append(title)
        info_card.append(desc)
        root.append(info_card)

        self._listbox = Gtk.ListBox()
        self._listbox.set_selection_mode(Gtk.SelectionMode.NONE)
        self._listbox.add_css_class("boxed-list")
        root.append(self._listbox)

    def set_chain(self, nodes: list[CriticalNode], blame_units: set[str]) -> None:
        """Renderiza los nodos de la cadena crítica."""
        self._listbox.remove_all()
        if not nodes:
            self._listbox.append(
                Adw.ActionRow(
                    title=tr("No critical chain data available"),
                    subtitle=tr(
                        "Run the analysis on a system with active systemd or try demo mode."
                    ),
                )
            )
            return

        for node in nodes:
            row = Gtk.ListBoxRow()
            row.set_activatable(False)

            outer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            outer.add_css_class("chain-row-card")
            outer.set_margin_start(min(node.depth, 8) * 20)

            prefix = "└─ " if node.depth > 0 else ""
            name_lbl = Gtk.Label(label=f"{prefix}{node.unit}")
            name_lbl.set_xalign(0)
            name_lbl.set_hexpand(True)
            name_lbl.add_css_class("heading" if node.depth == 0 else "body")
            outer.append(name_lbl)

            risk = classify_unit(node.unit)
            outer.append(make_risk_badge(risk.level))

            if node.at_ms is not None:
                at_lbl = Gtk.Label(label=f"@{format_duration(node.at_ms)}")
                at_lbl.add_css_class("chain-at")
                outer.append(at_lbl)

            if node.delta_ms is not None:
                delta_lbl = Gtk.Label(label=f"+{format_duration(node.delta_ms)}")
                if node.delta_ms >= 1500:
                    delta_lbl.add_css_class("chain-delta-high")
                elif node.delta_ms >= 400:
                    delta_lbl.add_css_class("chain-delta-medium")
                else:
                    delta_lbl.add_css_class("chain-delta-low")
                outer.append(delta_lbl)

            if node.unit in blame_units:
                btn = Gtk.Button(icon_name="go-next-symbolic")
                btn.add_css_class("flat")
                btn.set_valign(Gtk.Align.CENTER)
                btn.set_tooltip_text(tr("Inspect service"))
                btn.connect(
                    "clicked", lambda _b, u=node.unit: self._on_inspect_unit(u)
                )
                outer.append(btn)

            row.set_child(outer)
            self._listbox.append(row)
