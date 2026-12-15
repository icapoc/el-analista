"""Utilidades compartidas de interfaz para badges, tarjetas y barras visuales."""

from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk

from analista_inicio.i18n import tr
from analista_inicio.models import RiskLevel

RISK_LABELS: dict[RiskLevel, tuple[str, str]] = {
    RiskLevel.SAFE: ("Safe to optimize", "badge-safe"),
    RiskLevel.CAUTION: ("Caution", "badge-caution"),
    RiskLevel.CRITICAL: ("Critical", "badge-critical"),
    RiskLevel.UNKNOWN: ("Unclassified", "badge-unknown"),
}


def make_badge(text: str, css_class: str) -> Gtk.Label:
    """Crea una etiqueta tipo pill."""
    label = Gtk.Label(label=text)
    label.add_css_class("badge")
    label.add_css_class(css_class)
    label.set_valign(Gtk.Align.CENTER)
    return label


def make_risk_badge(level: RiskLevel) -> Gtk.Label:
    """Crea un badge estilizado según el nivel de riesgo."""
    text, css_class = RISK_LABELS[level]
    return make_badge(tr(text), css_class)


def make_state_badge(state: str | None) -> Gtk.Label:
    """Crea un badge para el estado del archivo de unidad."""
    clean = (state or tr("unknown")).strip() or tr("unknown")
    css_class = "badge-state-off" if clean in {"disabled", "masked", "static"} else "badge-state"
    return make_badge(clean, css_class)


def time_css_class(duration_ms: float) -> str:
    """Devuelve la clase de color según el impacto en milisegundos."""
    if duration_ms >= 1500:
        return "time-high"
    if duration_ms >= 400:
        return "time-medium"
    return "time-low"


def make_time_pill(duration_text: str, duration_ms: float) -> Gtk.Label:
    """Crea una etiqueta monoespaciada coloreada para el tiempo del servicio."""
    label = Gtk.Label(label=duration_text)
    label.add_css_class("time-pill")
    label.add_css_class(time_css_class(duration_ms))
    label.set_valign(Gtk.Align.CENTER)
    return label
