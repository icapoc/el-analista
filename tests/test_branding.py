"""Pruebas unitarias para metadatos de marca, créditos e ícono SVG."""

from __future__ import annotations

import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from analista_inicio import (
    APP_ICON,
    APP_ID,
    APP_NAME,
    COPR_URL,
    DEVELOPER_NAME,
    GITHUB_URL,
)


class BrandingTests(unittest.TestCase):
    def test_metadata_constants(self) -> None:
        self.assertEqual(APP_NAME, "El Analista")
        self.assertEqual(APP_ID, "io.github.icapoc.ElAnalista")
        self.assertEqual(APP_ICON, APP_ID)
        self.assertEqual(DEVELOPER_NAME, "icapoc")
        self.assertEqual(GITHUB_URL, "https://github.com/icapoc")
        self.assertEqual(COPR_URL, "https://copr.fedorainfracloud.org/coprs/icapoc/")

    def test_svg_icon_exists_and_is_valid_xml(self) -> None:
        svg_path = (
            Path(__file__).resolve().parent.parent
            / "analista_inicio"
            / "icons"
            / "hicolor"
            / "scalable"
            / "apps"
            / f"{APP_ICON}.svg"
        )
        self.assertTrue(svg_path.is_file(), f"Falta el ícono SVG en {svg_path}")
        tree = ET.parse(svg_path)
        root = tree.getroot()
        self.assertTrue(root.tag.endswith("svg"))


if __name__ == "__main__":
    unittest.main()
