"""Vista de resumen general del arranque y oportunidades rápidas de mejora."""

from __future__ import annotations

from collections.abc import Callable

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk

from analista_inicio.i18n import tr
from analista_inicio.models import AnalysisReport, BootPhase, BootSnapshot, RiskLevel
from analista_inicio.parser import format_duration
from analista_inicio.ui.widgets import make_risk_badge, make_state_badge, make_time_pill

_PHASE_RGB: dict[str, tuple[float, float, float]] = {
    "firmware": (0.56, 0.39, 0.82),
    "loader": (0.21, 0.52, 0.89),
    "kernel": (0.18, 0.76, 0.49),
    "initrd": (0.90, 0.65, 0.04),
    "userspace": (0.90, 0.38, 0.00),
}


class PhaseBar(Gtk.DrawingArea):
    """Barra proporcional dibujada con Cairo para las fases de arranque."""

    def __init__(self) -> None:
        super().__init__()
        self._phases: list[BootPhase] = []
        self.set_content_height(24)
        self.set_hexpand(True)
        self.set_draw_func(self._on_draw)

    def set_phases(self, phases: list[BootPhase]) -> None:
        """Actualiza las fases a dibujar."""
        self._phases = phases
        self.queue_draw()

    def _on_draw(
        self,
        _area: Gtk.DrawingArea,
        cr: object,
        width: int,
        height: int,
    ) -> None:
        if width <= 0 or height <= 0:
            return

        total = sum(max(p.duration_ms, 0.0) for p in self._phases)
        radius = 8.0

        # Clip redondeado exterior
        cr.new_sub_path()
        cr.arc(width - radius, radius, radius, -1.5708, 0)
        cr.arc(width - radius, height - radius, radius, 0, 1.5708)
        cr.arc(radius, height - radius, radius, 1.5708, 3.1416)
        cr.arc(radius, radius, radius, 3.1416, 4.7124)
        cr.close_path()
        cr.clip()

        if total <= 0:
            cr.set_source_rgba(0.5, 0.5, 0.5, 0.25)
            cr.rectangle(0, 0, width, height)
            cr.fill()
            return

        x = 0.0
        for idx, phase in enumerate(self._phases):
            fraction = phase.duration_ms / total
            seg_w = (width - x) if idx == len(self._phases) - 1 else max(2.0, width * fraction)
            r, g, b = _PHASE_RGB.get(phase.name, (0.4, 0.4, 0.4))
            cr.set_source_rgb(r, g, b)
            cr.rectangle(x, 0, seg_w, height)
            cr.fill()
            x += seg_w


class SummaryView(Gtk.ScrolledWindow):
    """Pestaña principal con métricas KPI, barra de fases y recomendaciones."""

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

        self._root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=20)
        clamp.set_child(self._root)
        self.set_child(clamp)

        # 1. Tarjetas KPI
        self._kpi_grid = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        self._kpi_grid.set_homogeneous(True)
        self._root.append(self._kpi_grid)

        self._total_val, self._total_sub = self._add_kpi_card(tr("Total boot time"))
        self._user_val, self._user_sub = self._add_kpi_card(tr("Userspace"))
        self._top_val, self._top_sub = self._add_kpi_card(tr("Slowest service"))
        self._diff_val, self._diff_sub = self._add_kpi_card(tr("Comparison"))

        # 2. Desglose de fases
        phases_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        phases_box.add_css_class("metric-card")
        phases_title = Gtk.Label(label=tr("Boot phase breakdown"))
        phases_title.set_xalign(0)
        phases_title.add_css_class("heading")
        phases_box.append(phases_title)

        self._phase_bar = PhaseBar()
        phases_box.append(self._phase_bar)

        self._legend_flow = Gtk.FlowBox()
        self._legend_flow.set_selection_mode(Gtk.SelectionMode.NONE)
        self._legend_flow.set_row_spacing(6)
        self._legend_flow.set_column_spacing(16)
        phases_box.append(self._legend_flow)

        self._raw_time_label = Gtk.Label()
        self._raw_time_label.set_xalign(0)
        self._raw_time_label.set_wrap(True)
        self._raw_time_label.add_css_class("caption")
        self._raw_time_label.add_css_class("dim-label")
        phases_box.append(self._raw_time_label)

        self._root.append(phases_box)

        # 3. Oportunidades rápidas
        self._opps_group = Adw.PreferencesGroup()
        self._opps_group.set_title(tr("Safe optimization opportunities"))
        self._opps_group.set_description(
            tr(
                "Non-essential services detected in this boot that can usually be disabled without affecting your desktop."
            )
        )
        self._root.append(self._opps_group)
        self._opps_rows: list[Gtk.Widget] = []

        # 4. Top 5 servicios más lentos
        self._top_group = Adw.PreferencesGroup()
        self._top_group.set_title(tr("Top 5 slowest units"))
        self._top_group.set_description(
            tr("Sorted by individual duration reported by systemd-analyze blame.")
        )
        self._root.append(self._top_group)
        self._top_rows: list[Gtk.Widget] = []

    def _add_kpi_card(self, title: str) -> tuple[Gtk.Label, Gtk.Label]:
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        card.add_css_class("metric-card")

        lbl_title = Gtk.Label(label=title)
        lbl_title.set_xalign(0)
        lbl_title.add_css_class("metric-label")

        lbl_val = Gtk.Label(label="—")
        lbl_val.set_xalign(0)
        lbl_val.add_css_class("metric-value")

        lbl_sub = Gtk.Label(label="")
        lbl_sub.set_xalign(0)
        lbl_sub.set_ellipsize(3)  # Pango.EllipsizeMode.END
        lbl_sub.add_css_class("metric-sub")

        card.append(lbl_title)
        card.append(lbl_val)
        card.append(lbl_sub)
        self._kpi_grid.append(card)
        return lbl_val, lbl_sub

    def _clear_flowbox(self, flow: Gtk.FlowBox) -> None:
        while (child := flow.get_first_child()) is not None:
            flow.remove(child)

    def _clear_group_rows(
        self, group: Adw.PreferencesGroup, tracked: list[Gtk.Widget]
    ) -> None:
        for row in tracked:
            group.remove(row)
        tracked.clear()

    def update_report(
        self, report: AnalysisReport, snapshots: list[BootSnapshot]
    ) -> None:
        """Rellena todas las tarjetas, la barra de fases y recomendaciones."""
        summary = report.summary
        self._total_val.set_label(format_duration(summary.total_ms))
        if summary.graphical_target_ms is not None:
            self._total_sub.set_label(
                tr("Desktop ready in {time}", time=format_duration(summary.graphical_target_ms))
            )
        else:
            self._total_sub.set_label(
                tr("{count} measured units", count=len(report.services))
            )

        if summary.userspace_ms is not None:
            pct = (
                (summary.userspace_ms / summary.total_ms) * 100.0
                if summary.total_ms > 0
                else 0.0
            )
            self._user_val.set_label(format_duration(summary.userspace_ms))
            self._user_sub.set_label(tr("{pct:.0f}% of total boot", pct=pct))
        else:
            self._user_val.set_label("—")
            self._user_sub.set_label(tr("Unavailable"))

        if report.services:
            top = report.services[0]
            self._top_val.set_label(format_duration(top.blame.duration_ms))
            self._top_sub.set_label(top.blame.unit)
            self._top_sub.set_tooltip_text(top.blame.unit)
        else:
            self._top_val.set_label("—")
            self._top_sub.set_label(tr("No services"))

        self._update_comparison_kpi(report, snapshots)

        # Barra de fases + leyenda
        self._phase_bar.set_phases(summary.phases)
        self._clear_flowbox(self._legend_flow)
        for phase in summary.phases:
            item = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
            dot = Gtk.Box()
            dot.add_css_class("legend-dot")
            dot.add_css_class(phase.color_class)
            dot.set_valign(Gtk.Align.CENTER)
            text = Gtk.Label(
                label=f"{phase.label}: {format_duration(phase.duration_ms)}"
            )
            text.add_css_class("caption")
            item.append(dot)
            item.append(text)
            self._legend_flow.append(item)

        self._raw_time_label.set_label(summary.raw_output.replace("\n", " · "))

        # Oportunidades seguras (>= 300ms y no deshabilitadas/enmascaradas)
        self._clear_group_rows(self._opps_group, self._opps_rows)
        opportunities = [
            svc
            for svc in report.services
            if svc.risk.level == RiskLevel.SAFE
            and svc.blame.duration_ms >= 300.0
            and (svc.unit_file_state or "").lower() not in {"disabled", "masked"}
        ][:6]

        if not opportunities:
            row = Adw.ActionRow(
                title=tr("No obvious slow non-essential services detected"),
                subtitle=tr(
                    "Current top times belong to essential services or require manual review."
                ),
            )
            self._opps_group.add(row)
            self._opps_rows.append(row)
        else:
            for svc in opportunities:
                row = Adw.ActionRow(
                    title=svc.blame.unit,
                    subtitle=f"{svc.risk.title} — {svc.risk.advice}",
                )
                row.set_subtitle_lines(2)
                row.add_suffix(make_time_pill(format_duration(svc.blame.duration_ms), svc.blame.duration_ms))
                btn = Gtk.Button(label=tr("Review"))
                btn.set_valign(Gtk.Align.CENTER)
                btn.add_css_class("flat")
                btn.connect("clicked", lambda _b, u=svc.blame.unit: self._on_inspect_unit(u))
                row.add_suffix(btn)
                self._opps_group.add(row)
                self._opps_rows.append(row)

        # Top 5
        self._clear_group_rows(self._top_group, self._top_rows)
        for svc in report.services[:5]:
            row = Adw.ActionRow(
                title=svc.blame.unit,
                subtitle=svc.description or svc.risk.title,
            )
            row.add_suffix(make_state_badge(svc.unit_file_state))
            row.add_suffix(make_risk_badge(svc.risk.level))
            row.add_suffix(
                make_time_pill(format_duration(svc.blame.duration_ms), svc.blame.duration_ms)
            )
            btn = Gtk.Button(icon_name="go-next-symbolic")
            btn.set_valign(Gtk.Align.CENTER)
            btn.add_css_class("flat")
            btn.set_tooltip_text(tr("View details in Services tab"))
            btn.connect("clicked", lambda _b, u=svc.blame.unit: self._on_inspect_unit(u))
            row.add_suffix(btn)
            self._top_group.add(row)
            self._top_rows.append(row)

    def _update_comparison_kpi(
        self, report: AnalysisReport, snapshots: list[BootSnapshot]
    ) -> None:
        if report.is_demo:
            self._diff_val.set_label(tr("Demo mode"))
            self._diff_sub.set_label(tr("No real history compared"))
            return

        previous = [s for s in snapshots if s.boot_id != report.boot_id]
        if not previous:
            self._diff_val.set_label(tr("1st record"))
            self._diff_sub.set_label(tr("Reboot after optimizing to compare"))
            return

        prev = previous[0]
        delta = report.summary.total_ms - prev.total_ms
        if abs(delta) < 100.0:
            self._diff_val.set_label(tr("No change"))
            self._diff_sub.set_label(
                tr("Previous: {time}", time=format_duration(prev.total_ms))
            )
        elif delta < 0:
            self._diff_val.set_label(f"-{format_duration(abs(delta))}")
            self._diff_sub.set_label(tr("Faster than previous boot"))
        else:
            self._diff_val.set_label(f"+{format_duration(delta)}")
            self._diff_sub.set_label(tr("Slower than previous boot"))
