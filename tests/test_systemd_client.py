"""Pruebas unitarias para `SystemdClient`."""

from __future__ import annotations

import subprocess
import unittest
from unittest.mock import patch

from analista_inicio.models import ChangeRecord
from analista_inicio.systemd_client import (
    ActionFailedError,
    AuthCancelledError,
    SystemdClient,
    validate_unit_name,
)


class SystemdClientTests(unittest.TestCase):
    def test_validate_unit_name(self) -> None:
        self.assertEqual(
            validate_unit_name("NetworkManager-wait-online.service"),
            "NetworkManager-wait-online.service",
        )
        self.assertEqual(
            validate_unit_name("systemd-fsck@dev-nvme0n1p1.service"),
            "systemd-fsck@dev-nvme0n1p1.service",
        )
        for bad in ("", "-flag", "cups.service; rm -rf /", "foo bar.service", "../bad"):
            with self.assertRaises(ValueError):
                validate_unit_name(bad)

    def test_critical_unit_blocked_in_backend(self) -> None:
        client = SystemdClient(demo=True)
        for unit in ("gdm.service", "systemd-udevd.service", "dbus-broker.service"):
            with self.assertRaises(ActionFailedError):
                client.run_unit_action(unit, "disable")
            with self.assertRaises(ActionFailedError):
                client.run_unit_action(unit, "mask")

    def test_demo_mode_end_to_end(self) -> None:
        client = SystemdClient(demo=True)
        report = client.collect_report()
        self.assertTrue(report.is_demo)
        self.assertGreater(len(report.services), 5)
        self.assertGreater(len(report.critical_chain), 3)

        details = client.get_unit_details("ModemManager.service")
        self.assertEqual(details.unit_file_state, "enabled")

        prev_state, new_state = client.run_unit_action("ModemManager.service", "disable")
        self.assertEqual(prev_state, "enabled")
        self.assertEqual(new_state, "disabled")

        rec = ChangeRecord(
            id="1",
            timestamp="2026-12-15T12:00:00+00:00",
            unit="ModemManager.service",
            action="disable",
            previous_state="enabled",
            new_state="disabled",
        )
        _, reverted_state = client.revert_change(rec)
        self.assertEqual(reverted_state, "enabled")

    def test_pkexec_auth_cancelled(self) -> None:
        client = SystemdClient(demo=False)

        def fake_run(args, capture_output=True, text=True, env=None, timeout=20):
            if args[:2] == ["systemctl", "is-enabled"]:
                return subprocess.CompletedProcess(args, 0, stdout="enabled\n", stderr="")
            if args[0] == "pkexec":
                return subprocess.CompletedProcess(args, 126, stdout="", stderr="Dismissed")
            raise AssertionError(f"Comando inesperado: {args}")

        with patch("analista_inicio.systemd_client.subprocess.run", side_effect=fake_run):
            with self.assertRaises(AuthCancelledError):
                client.run_unit_action("cups.service", "disable")


if __name__ == "__main__":
    unittest.main()
