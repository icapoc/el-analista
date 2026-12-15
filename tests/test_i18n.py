"""Unit tests for EN/ES localization detection and translation."""

from __future__ import annotations

import os
import unittest
from unittest.mock import patch

from analista_inicio.i18n import detect_language, tr
from analista_inicio.knowledge_base import classify_unit


class I18nTests(unittest.TestCase):
    def test_english_locale_returns_english(self) -> None:
        with patch.dict(os.environ, {"LC_ALL": "en_US.UTF-8", "LANG": "en_US.UTF-8"}, clear=False):
            self.assertEqual(detect_language(), "en")
            self.assertEqual(tr("Summary"), "Summary")
            self.assertEqual(tr("Services"), "Services")
            risk = classify_unit("NetworkManager-wait-online.service")
            self.assertEqual(risk.title, "Network wait at boot")

    def test_spanish_locale_returns_spanish(self) -> None:
        with patch.dict(os.environ, {"LC_ALL": "es_ES.UTF-8", "LANG": "es_ES.UTF-8"}, clear=False):
            self.assertEqual(detect_language(), "es")
            self.assertEqual(tr("Summary"), "Resumen")
            self.assertEqual(tr("Services"), "Servicios")
            risk = classify_unit("NetworkManager-wait-online.service")
            self.assertEqual(risk.title, "Espera de red al arranque")


if __name__ == "__main__":
    unittest.main()
