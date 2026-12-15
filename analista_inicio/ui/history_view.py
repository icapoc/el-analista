"""Pestaña de historial de cambios reversibles y evolución entre arranques."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk

from analista_inicio.i18n import tr
from analista_inicio.models import BootSnapshot, ChangeRecord
from analista_inicio.parser import format_duration
from analista_inicio.ui.widgets import make_badge


def _format_iso(ts: str) -> str:
    try:
        dt = datetime.fromisoformat(ts)
        return dt.astimezone().strftime("%d/%m/%Y %H:%M")
    except ValueError:
        return ts


class HistoryView(Gtk.ScrolledWindow):
    """Muestra cambios aplicados con botón de reversión y tiempos históricos de arranque."""

    def __init__(self, on_revert: Callable[[ChangeRecord], None]) -> None:
        super().__init__()
        self._on_revert = on_revert
        self.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)

        clamp = Adw.Clamp()
        clamp.set_maximum_size(940)
        clamp.set_margin_top(20)
        clamp.set_margin_bottom(28)
        clamp.set_margin_start(18)
        clamp.set_margin_end(18)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=22)
        clamp.set_child(root)
        self.set_child(clamp)

        self._changes_group = Adw.PreferencesGroup()
        self._changes_group.set_title(tr("Applied service changes"))
        self._changes_group.set_description(
            tr("Every modification is recorded here so you can revert it in one click.")
        )
        root.append(self._changes_group)
        self._change_rows: list[Gtk.Widget] = []

        self._boots_group = Adw.PreferencesGroup()
        self._boots_group.set_title(tr("Boot time evolution"))
        self._boots_group.set_description(
            tr("Snapshots saved automatically per real boot (excludes demo mode).")
        )
        root.append(self._boots_group)
        self._boot_rows: list[Gtk.Widget] = []

    def _clear_rows(
        self, group: Adw.PreferencesGroup, tracked: list[Gtk.Widget]
    ) -> None:
        for row in tracked:
            group.remove(row)
        tracked.clear()

    def update_history(
        self, changes: list[ChangeRecord], snapshots: list[BootSnapshot]
    ) -> None:
        """Actualiza ambas secciones con los datos persistidos."""
        self._clear_rows(self._changes_group, self._change_rows)
        if not changes:
            row = Adw.ActionRow(
                title=tr("No services modified yet"),
                subtitle=tr(
                    "When you disable or mask a unit in the Services tab, it will appear here."
                ),
            )
            self._changes_group.add(row)
            self._change_rows.append(row)
        else:
            for rec in changes:
                row = Adw.ActionRow(
                    title=rec.unit,
                    subtitle=tr(
                        "{date} · Action: {action} ({prev} → {new})",
                        date=_format_iso(rec.timestamp),
                        action=rec.action,
                        prev=rec.previous_state,
                        new=rec.new_state,
                    ),
                )
                if rec.reverted:
                    row.add_suffix(make_badge(tr("Reverted"), "badge-state-off"))
                else:
                    btn = Gtk.Button(label=tr("Revert"))
                    btn.set_valign(Gtk.Align.CENTER)
                    btn.set_icon_name("edit-undo-symbolic")
                    btn.set_tooltip_text(
                        tr(
                            "Restore {unit} to its previous state ({prev})",
                            unit=rec.unit,
                            prev=rec.previous_state,
                        )
                    )
                    btn.connect("clicked", lambda _b, r=rec: self._on_revert(r))
                    row.add_suffix(btn)
                self._changes_group.add(row)
                self._change_rows.append(row)

        self._clear_rows(self._boots_group, self._boot_rows)
        if not snapshots:
            row = Adw.ActionRow(
                title=tr("No real boot snapshots yet"),
                subtitle=tr(
                    "Each boot will be recorded by its boot_id when running on your Fedora system."
                ),
            )
            self._boots_group.add(row)
            self._boot_rows.append(row)
        else:
            for idx, snap in enumerate(snapshots):
                parts = [tr("Total: {time}", time=format_duration(snap.total_ms))]
                if snap.userspace_ms is not None:
                    parts.append(
                        tr("Userspace: {time}", time=format_duration(snap.userspace_ms))
                    )
                if snap.top_unit and snap.top_unit_ms is not None:
                    parts.append(
                        tr(
                            "Slowest: {unit} ({time})",
                            unit=snap.top_unit,
                            time=format_duration(snap.top_unit_ms),
                        )
                    )
                row = Adw.ActionRow(
                    title=_format_iso(snap.timestamp),
                    subtitle=" · ".join(parts),
                )
                if idx + 1 < len(snapshots):
                    older = snapshots[idx + 1]
                    diff = snap.total_ms - older.total_ms
                    if abs(diff) >= 100.0:
                        if diff < 0:
                            row.add_suffix(
                                make_badge(
                                    f"-{format_duration(abs(diff))}", "badge-safe"
                                )
                            )
                        else:
                            row.add_suffix(
                                make_badge(f"+{format_duration(diff)}", "badge-caution")
                            )
                else:
                    row.add_suffix(make_badge(tr("Baseline"), "badge-unknown"))

                self._boots_group.add(row)
                self._boot_rows.append(row)
