"""Pestaña interactiva de servicios con búsqueda, filtros y acciones seguras."""

from __future__ import annotations

import threading
from collections.abc import Callable

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk

from analista_inicio.i18n import tr
from analista_inicio.knowledge_base import is_unit_modifiable
from analista_inicio.models import RiskInfo, RiskLevel, ServiceAnalysis, UnitDetails
from analista_inicio.parser import format_duration
from analista_inicio.systemd_client import SystemdClient, SystemdError
from analista_inicio.ui.widgets import make_risk_badge, make_state_badge, make_time_pill


class ServicesView(Gtk.Box):
    """Lista filtrable y accionable de servicios ordenados por tiempo de arranque."""

    def __init__(
        self,
        client_getter: Callable[[], SystemdClient],
        on_request_action: Callable[[str, str, RiskInfo], None],
    ) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self._client_getter = client_getter
        self._on_request_action = on_request_action
        self._services: list[ServiceAnalysis] = []
        self._active_filter: RiskLevel | None = None
        self._search_text: str = ""
        self._expanded_loaded: set[str] = set()
        self._details_cache: dict[str, UnitDetails] = {}

        # Banner educativo descartable
        self._info_banner = Adw.Banner(
            title=tr(
                "systemd starts many services in parallel, so individual times add up to more than total boot time. Focus on the top items or the Critical Chain."
            )
        )
        self._info_banner.set_button_label(tr("Got it"))
        self._info_banner.set_revealed(True)
        self._info_banner.connect("button-clicked", lambda b: b.set_revealed(False))
        self.append(self._info_banner)

        # Barra de búsqueda y filtros
        controls_clamp = Adw.Clamp()
        controls_clamp.set_maximum_size(940)
        controls_clamp.set_margin_top(14)
        controls_clamp.set_margin_bottom(8)
        controls_clamp.set_margin_start(18)
        controls_clamp.set_margin_end(18)

        controls_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        controls_clamp.set_child(controls_box)

        search_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self._search_entry = Gtk.SearchEntry()
        self._search_entry.set_placeholder_text(
            tr(
                "Search service by name or description (e.g. NetworkManager, cups, bluetooth)..."
            )
        )
        self._search_entry.set_hexpand(True)
        self._search_entry.connect("search-changed", self._on_search_changed)
        search_row.append(self._search_entry)

        self._count_label = Gtk.Label(label=tr("0 services"))
        self._count_label.add_css_class("dim-label")
        self._count_label.add_css_class("caption")
        search_row.append(self._count_label)
        controls_box.append(search_row)

        filter_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        filter_box.add_css_class("linked")
        self._filter_buttons: dict[RiskLevel | None, Gtk.ToggleButton] = {}
        for level, label in [
            (None, tr("All")),
            (RiskLevel.SAFE, tr("Safe")),
            (RiskLevel.CAUTION, tr("Caution")),
            (RiskLevel.CRITICAL, tr("Critical")),
            (RiskLevel.UNKNOWN, tr("Unclassified")),
        ]:
            btn = Gtk.ToggleButton(label=label)
            btn.set_active(level is None)
            btn.connect("toggled", self._on_filter_toggled, level)
            filter_box.append(btn)
            self._filter_buttons[level] = btn
        controls_box.append(filter_box)
        self.append(controls_clamp)

        # Lista desplazable
        scroll = Gtk.ScrolledWindow()
        scroll.set_vexpand(True)
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)

        list_clamp = Adw.Clamp()
        list_clamp.set_maximum_size(940)
        list_clamp.set_margin_top(6)
        list_clamp.set_margin_bottom(28)
        list_clamp.set_margin_start(18)
        list_clamp.set_margin_end(18)

        self._listbox = Gtk.ListBox()
        self._listbox.set_selection_mode(Gtk.SelectionMode.NONE)
        self._listbox.add_css_class("boxed-list")
        list_clamp.set_child(self._listbox)
        scroll.set_child(list_clamp)
        self.append(scroll)

    def set_services(self, services: list[ServiceAnalysis]) -> None:
        """Actualiza la lista completa de servicios."""
        self._services = services
        self._expanded_loaded.clear()
        self._details_cache.clear()
        self._render_list()

    def update_unit_state(self, unit: str, new_state: str) -> None:
        """Actualiza localmente el estado de una unidad tras aplicar una acción."""
        for svc in self._services:
            if svc.blame.unit == unit:
                svc.unit_file_state = new_state
        self._details_cache.pop(unit, None)
        self._expanded_loaded.discard(unit)
        self._render_list()

    def focus_unit(self, unit: str) -> None:
        """Filtra para mostrar directamente una unidad específica."""
        self._set_active_filter(None)
        self._search_entry.set_text(unit)

    def _set_active_filter(self, target: RiskLevel | None) -> None:
        self._active_filter = target
        for level, btn in self._filter_buttons.items():
            btn.handler_block_by_func(self._on_filter_toggled)
            btn.set_active(level == target)
            btn.handler_unblock_by_func(self._on_filter_toggled)
        self._render_list()

    def _on_filter_toggled(
        self, button: Gtk.ToggleButton, level: RiskLevel | None
    ) -> None:
        if not button.get_active():
            if self._active_filter == level:
                button.handler_block_by_func(self._on_filter_toggled)
                button.set_active(True)
                button.handler_unblock_by_func(self._on_filter_toggled)
            return
        self._set_active_filter(level)

    def _on_search_changed(self, entry: Gtk.SearchEntry) -> None:
        self._search_text = entry.get_text().strip().lower()
        self._render_list()

    def _filtered_services(self) -> list[ServiceAnalysis]:
        result: list[ServiceAnalysis] = []
        for svc in self._services:
            if self._active_filter is not None and svc.risk.level != self._active_filter:
                continue
            if self._search_text:
                haystack = " ".join(
                    [
                        svc.blame.unit,
                        svc.description or "",
                        svc.risk.title,
                        svc.risk.summary,
                    ]
                ).lower()
                if self._search_text not in haystack:
                    continue
            result.append(svc)
        return result

    def _render_list(self) -> None:
        self._listbox.remove_all()
        items = self._filtered_services()
        self._count_label.set_label(
            tr("Showing {shown} of {total} units", shown=len(items), total=len(self._services))
        )

        if not items:
            empty = Adw.ActionRow(
                title=tr("No services match the current filter"),
                subtitle=tr("Try clearing the search text or selecting 'All'."),
            )
            self._listbox.append(empty)
            return

        max_ms = max((s.blame.duration_ms for s in self._services), default=1.0) or 1.0

        for svc in items:
            row = self._build_service_row(svc, max_ms)
            self._listbox.append(row)

    def _build_service_row(
        self, svc: ServiceAnalysis, max_ms: float
    ) -> Adw.ExpanderRow:
        row = Adw.ExpanderRow()
        row.set_title(GLib.markup_escape_text(svc.blame.unit))
        subtitle_text = svc.description or svc.risk.title
        row.set_subtitle(GLib.markup_escape_text(subtitle_text))

        # Barra compacta de proporción relativa
        bar = Gtk.ProgressBar()
        bar.set_fraction(min(1.0, max(0.03, svc.blame.duration_ms / max_ms)))
        bar.set_valign(Gtk.Align.CENTER)
        bar.set_size_request(76, -1)
        bar.set_tooltip_text(
            tr("Duration in this boot: {time}", time=format_duration(svc.blame.duration_ms))
        )

        row.add_suffix(bar)
        row.add_suffix(make_state_badge(svc.unit_file_state))
        row.add_suffix(make_risk_badge(svc.risk.level))
        row.add_suffix(
            make_time_pill(format_duration(svc.blame.duration_ms), svc.blame.duration_ms)
        )

        # Contenido expandido
        detail_container = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        detail_container.add_css_class("detail-box")

        summary_lbl = Gtk.Label(label=svc.risk.summary)
        summary_lbl.set_xalign(0)
        summary_lbl.set_wrap(True)
        detail_container.append(summary_lbl)

        advice_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        advice_box.add_css_class("detail-advice")
        advice_title = Gtk.Label(label=tr("Fedora Recommendation"))
        advice_title.set_xalign(0)
        advice_title.add_css_class("heading")
        advice_lbl = Gtk.Label(label=svc.risk.advice)
        advice_lbl.set_xalign(0)
        advice_lbl.set_wrap(True)
        advice_box.append(advice_title)
        advice_box.append(advice_lbl)
        detail_container.append(advice_box)

        meta_lbl = Gtk.Label(label=tr("Loading systemd technical details..."))
        meta_lbl.set_xalign(0)
        meta_lbl.set_wrap(True)
        meta_lbl.add_css_class("caption")
        meta_lbl.add_css_class("dim-label")
        detail_container.append(meta_lbl)

        actions_box = self._build_action_buttons(svc)
        detail_container.append(actions_box)

        child_row = Gtk.ListBoxRow()
        child_row.set_activatable(False)
        child_row.set_child(detail_container)
        row.add_row(child_row)

        row.connect(
            "notify::expanded",
            self._on_row_expanded,
            svc.blame.unit,
            meta_lbl,
        )
        return row

    def _build_action_buttons(self, svc: ServiceAnalysis) -> Gtk.Box:
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        box.set_margin_top(4)

        can_disable, can_mask, reason = is_unit_modifiable(
            svc.blame.unit, svc.risk, svc.unit_file_state
        )
        state = (svc.unit_file_state or "").strip().lower()

        if not can_disable and not can_mask:
            lock_icon = Gtk.Image.new_from_icon_name("system-lock-screen-symbolic")
            lock_lbl = Gtk.Label(label=reason or tr("Protected service."))
            lock_lbl.add_css_class("dim-label")
            lock_lbl.set_wrap(True)
            box.append(lock_icon)
            box.append(lock_lbl)
            return box

        if state == "masked":
            btn_unmask = Gtk.Button(label=tr("Unmask"))
            btn_unmask.add_css_class("suggested-action")
            btn_unmask.connect(
                "clicked",
                lambda _b, u=svc.blame.unit, r=svc.risk: self._on_request_action(
                    u, "unmask", r
                ),
            )
            box.append(btn_unmask)
        elif state == "disabled":
            btn_enable = Gtk.Button(label=tr("Enable"))
            btn_enable.add_css_class("suggested-action")
            btn_enable.connect(
                "clicked",
                lambda _b, u=svc.blame.unit, r=svc.risk: self._on_request_action(
                    u, "enable", r
                ),
            )
            box.append(btn_enable)

            if can_mask:
                btn_mask = Gtk.Button(label=tr("Mask"))
                btn_mask.add_css_class("destructive-action")
                btn_mask.connect(
                    "clicked",
                    lambda _b, u=svc.blame.unit, r=svc.risk: self._on_request_action(
                        u, "mask", r
                    ),
                )
                box.append(btn_mask)
        else:
            if can_disable:
                btn_disable = Gtk.Button(label=tr("Disable"))
                btn_disable.add_css_class("destructive-action")
                btn_disable.connect(
                    "clicked",
                    lambda _b, u=svc.blame.unit, r=svc.risk: self._on_request_action(
                        u, "disable", r
                    ),
                )
                box.append(btn_disable)

            if can_mask:
                btn_mask = Gtk.Button(label=tr("Mask"))
                btn_mask.set_tooltip_text(
                    tr("Blocks even indirect activation by other services or sockets")
                )
                btn_mask.connect(
                    "clicked",
                    lambda _b, u=svc.blame.unit, r=svc.risk: self._on_request_action(
                        u, "mask", r
                    ),
                )
                box.append(btn_mask)

            if reason:
                note = Gtk.Label(label=reason)
                note.set_wrap(True)
                note.add_css_class("caption")
                note.add_css_class("dim-label")
                box.append(note)

        return box

    def _on_row_expanded(
        self,
        row: Adw.ExpanderRow,
        _param: object,
        unit: str,
        meta_lbl: Gtk.Label,
    ) -> None:
        if not row.get_expanded():
            return

        if unit in self._details_cache:
            self._apply_details(meta_lbl, self._details_cache[unit])
            return

        if unit in self._expanded_loaded:
            return
        self._expanded_loaded.add(unit)

        def worker() -> None:
            try:
                details = self._client_getter().get_unit_details(unit)
                GLib.idle_add(self._on_details_loaded, unit, details, meta_lbl)
            except SystemdError as exc:
                GLib.idle_add(
                    meta_lbl.set_label, tr("Could not read properties: {err}", err=exc)
                )

        threading.Thread(target=worker, daemon=True).start()

    def _on_details_loaded(
        self, unit: str, details: UnitDetails, meta_lbl: Gtk.Label
    ) -> bool:
        self._details_cache[unit] = details
        self._apply_details(meta_lbl, details)
        return False

    def _apply_details(self, meta_lbl: Gtk.Label, details: UnitDetails) -> None:
        lines = [
            tr(
                "State: {active} ({sub}) · Unit file: {file_state}",
                active=details.active_state,
                sub=details.sub_state,
                file_state=details.unit_file_state or tr("unknown"),
            ),
        ]
        if details.fragment_path:
            lines.append(tr("Definition: {path}", path=details.fragment_path))
        if details.wanted_by:
            lines.append(tr("Wanted by: {units}", units=", ".join(details.wanted_by[:5])))
        meta_lbl.set_label("\n".join(lines))
