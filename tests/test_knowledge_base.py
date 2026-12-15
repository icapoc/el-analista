"""Pruebas unitarias para la base de conocimiento de Fedora."""

from __future__ import annotations

import unittest

from analista_inicio.knowledge_base import classify_unit, is_unit_modifiable
from analista_inicio.models import RiskLevel


class KnowledgeBaseTests(unittest.TestCase):
    def test_classify_known_units(self) -> None:
        safe = classify_unit("NetworkManager-wait-online.service")
        self.assertEqual(safe.level, RiskLevel.SAFE)
        self.assertTrue(safe.can_modify)

        caution = classify_unit("akmods.service")
        self.assertEqual(caution.level, RiskLevel.CAUTION)
        self.assertTrue(caution.can_modify)

        critical = classify_unit("gdm.service")
        self.assertEqual(critical.level, RiskLevel.CRITICAL)
        self.assertFalse(critical.can_modify)

    def test_classify_prefix_and_suffix_rules(self) -> None:
        dev = classify_unit("dev-nvme0n1p2.device")
        self.assertEqual(dev.level, RiskLevel.CRITICAL)
        self.assertFalse(dev.can_modify)

        fsck = classify_unit("systemd-fsck@dev-sda1.service")
        self.assertEqual(fsck.level, RiskLevel.CRITICAL)
        self.assertFalse(fsck.can_modify)

        mount = classify_unit("boot-efi.mount")
        self.assertEqual(mount.level, RiskLevel.CRITICAL)
        self.assertFalse(mount.can_modify)

        unknown = classify_unit("mi-servicio-personalizado.service")
        self.assertEqual(unknown.level, RiskLevel.UNKNOWN)
        self.assertTrue(unknown.can_modify)

    def test_is_unit_modifiable_rules(self) -> None:
        gdm_risk = classify_unit("gdm.service")
        self.assertEqual(
            is_unit_modifiable("gdm.service", gdm_risk, "enabled")[:2],
            (False, False),
        )

        plymouth_risk = classify_unit("plymouth-quit-wait.service")
        can_disable, can_mask, reason = is_unit_modifiable(
            "plymouth-quit-wait.service", plymouth_risk, "static"
        )
        self.assertFalse(can_disable)
        self.assertTrue(can_mask)
        self.assertIsNotNone(reason)

        nm_wait = classify_unit("NetworkManager-wait-online.service")
        self.assertEqual(
            is_unit_modifiable("NetworkManager-wait-online.service", nm_wait, "enabled"),
            (True, True, None),
        )


if __name__ == "__main__":
    unittest.main()
