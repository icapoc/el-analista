"""Pruebas unitarias para `HistoryStore`."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from analista_inicio.history import HistoryStore
from analista_inicio.systemd_client import SystemdClient


class HistoryStoreTests(unittest.TestCase):
    def test_record_boot_deduplication_and_demo_exclusion(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            store = HistoryStore(Path(tmpdir) / "history.json")
            demo_report = SystemdClient(demo=True).build_demo_report()

            # Demo no debe guardarse en el historial real de arranques
            self.assertFalse(store.record_boot(demo_report))
            self.assertEqual(store.get_boot_snapshots(), [])

            # Arranque real sí se guarda y se deduplica por boot_id
            demo_report.is_demo = False
            demo_report.boot_id = "boot-uuid-123"
            self.assertTrue(store.record_boot(demo_report))
            self.assertFalse(store.record_boot(demo_report))

            snapshots = store.get_boot_snapshots()
            self.assertEqual(len(snapshots), 1)
            self.assertEqual(snapshots[0].boot_id, "boot-uuid-123")
            self.assertEqual(snapshots[0].top_unit, "NetworkManager-wait-online.service")

    def test_record_and_revert_change(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            store = HistoryStore(Path(tmpdir) / "history.json")
            rec = store.record_change(
                "ModemManager.service", "disable", "enabled", "disabled"
            )
            changes = store.get_changes()
            self.assertEqual(len(changes), 1)
            self.assertFalse(changes[0].reverted)

            store.mark_reverted(rec.id)
            changes_after = store.get_changes()
            self.assertTrue(changes_after[0].reverted)

    def test_corrupt_json_falls_back_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "history.json"
            path.write_text("{corrupto", encoding="utf-8")
            store = HistoryStore(path)
            self.assertEqual(store.get_changes(), [])
            self.assertEqual(store.get_boot_snapshots(), [])


if __name__ == "__main__":
    unittest.main()
