"""Almacenamiento persistente del historial de cambios y tiempos de arranque."""

from __future__ import annotations

import json
import os
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from analista_inicio.models import AnalysisReport, BootSnapshot, ChangeRecord

_MAX_BOOT_SNAPSHOTS = 50


def default_history_path() -> Path:
    """Devuelve la ruta XDG por defecto para `history.json`."""
    xdg_data_home = os.environ.get("XDG_DATA_HOME", "").strip()
    base_dir = Path(xdg_data_home) if xdg_data_home else Path.home() / ".local" / "share"
    return base_dir / "analista-inicio" / "history.json"


class HistoryStore:
    """Gestiona la lectura y escritura atómica del historial de cambios y arranques."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or default_history_path()

    def load(self) -> dict[str, Any]:
        """Carga el archivo JSON; si falta o está corrupto devuelve estructura vacía."""
        default_data: dict[str, Any] = {"boots": [], "changes": []}
        if not self.path.exists():
            return default_data

        try:
            raw = self.path.read_text(encoding="utf-8")
            parsed = json.loads(raw)
            if not isinstance(parsed, dict):
                return default_data
            boots = parsed.get("boots", [])
            changes = parsed.get("changes", [])
            return {
                "boots": boots if isinstance(boots, list) else [],
                "changes": changes if isinstance(changes, list) else [],
            }
        except (OSError, json.JSONDecodeError):
            return default_data

    def _save(self, data: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(
            prefix=".history-", suffix=".tmp", dir=str(self.path.parent)
        )
        tmp_path = Path(tmp_name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(data, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
            os.replace(tmp_path, self.path)
        finally:
            if tmp_path.exists():
                tmp_path.unlink(missing_ok=True)

    def record_boot(self, report: AnalysisReport) -> bool:
        """Guarda una instantánea del arranque actual si no es demo y el boot_id es nuevo."""
        if report.is_demo or not report.boot_id:
            return False

        data = self.load()
        boots: list[dict[str, Any]] = data["boots"]
        if any(item.get("boot_id") == report.boot_id for item in boots):
            return False

        top_service = report.services[0] if report.services else None
        snapshot = {
            "boot_id": report.boot_id,
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "total_ms": round(report.summary.total_ms, 2),
            "userspace_ms": (
                round(report.summary.userspace_ms, 2)
                if report.summary.userspace_ms is not None
                else None
            ),
            "kernel_ms": (
                round(report.summary.kernel_ms, 2)
                if report.summary.kernel_ms is not None
                else None
            ),
            "initrd_ms": (
                round(report.summary.initrd_ms, 2)
                if report.summary.initrd_ms is not None
                else None
            ),
            "top_unit": top_service.blame.unit if top_service else None,
            "top_unit_ms": (
                round(top_service.blame.duration_ms, 2) if top_service else None
            ),
        }
        boots.append(snapshot)
        if len(boots) > _MAX_BOOT_SNAPSHOTS:
            data["boots"] = boots[-_MAX_BOOT_SNAPSHOTS:]
        self._save(data)
        return True

    def get_boot_snapshots(self) -> list[BootSnapshot]:
        """Devuelve la lista de arranques registrados (más recientes primero)."""
        data = self.load()
        snapshots: list[BootSnapshot] = []
        for item in reversed(data["boots"]):
            try:
                snapshots.append(
                    BootSnapshot(
                        boot_id=str(item["boot_id"]),
                        timestamp=str(item["timestamp"]),
                        total_ms=float(item["total_ms"]),
                        userspace_ms=(
                            float(item["userspace_ms"])
                            if item.get("userspace_ms") is not None
                            else None
                        ),
                        kernel_ms=(
                            float(item["kernel_ms"])
                            if item.get("kernel_ms") is not None
                            else None
                        ),
                        initrd_ms=(
                            float(item["initrd_ms"])
                            if item.get("initrd_ms") is not None
                            else None
                        ),
                        top_unit=item.get("top_unit"),
                        top_unit_ms=(
                            float(item["top_unit_ms"])
                            if item.get("top_unit_ms") is not None
                            else None
                        ),
                    )
                )
            except (KeyError, TypeError, ValueError):
                continue
        return snapshots

    def record_change(
        self,
        unit: str,
        action: str,
        previous_state: str,
        new_state: str,
    ) -> ChangeRecord:
        """Registra una modificación de servicio para poder revertirla luego."""
        data = self.load()
        record = ChangeRecord(
            id=uuid.uuid4().hex[:12],
            timestamp=datetime.now(timezone.utc).isoformat(timespec="seconds"),
            unit=unit,
            action=action,
            previous_state=previous_state,
            new_state=new_state,
            reverted=False,
        )
        data["changes"].append(
            {
                "id": record.id,
                "timestamp": record.timestamp,
                "unit": record.unit,
                "action": record.action,
                "previous_state": record.previous_state,
                "new_state": record.new_state,
                "reverted": record.reverted,
            }
        )
        self._save(data)
        return record

    def mark_reverted(self, record_id: str) -> None:
        """Marca un cambio como revertido."""
        data = self.load()
        changed = False
        for item in data["changes"]:
            if item.get("id") == record_id:
                item["reverted"] = True
                changed = True
                break
        if changed:
            self._save(data)

    def get_changes(self) -> list[ChangeRecord]:
        """Devuelve los cambios aplicados ordenados del más reciente al más antiguo."""
        data = self.load()
        records: list[ChangeRecord] = []
        for item in reversed(data["changes"]):
            try:
                records.append(
                    ChangeRecord(
                        id=str(item["id"]),
                        timestamp=str(item["timestamp"]),
                        unit=str(item["unit"]),
                        action=str(item["action"]),
                        previous_state=str(item["previous_state"]),
                        new_state=str(item["new_state"]),
                        reverted=bool(item.get("reverted", False)),
                    )
                )
            except (KeyError, TypeError):
                continue
        return records
