"""Pruebas unitarias para el módulo `parser`."""

from __future__ import annotations

import unittest

from analista_inicio.parser import (
    BootNotFinishedError,
    ParseError,
    format_duration,
    parse_blame_output,
    parse_critical_chain_output,
    parse_duration_ms,
    parse_systemctl_show,
    parse_time_output,
)


class ParserTests(unittest.TestCase):
    def test_parse_duration_ms_variants(self) -> None:
        self.assertAlmostEqual(parse_duration_ms("852ms"), 852.0)
        self.assertAlmostEqual(parse_duration_ms("450us"), 0.45)
        self.assertAlmostEqual(parse_duration_ms("450µs"), 0.45)
        self.assertAlmostEqual(parse_duration_ms("12.345s"), 12345.0)
        self.assertAlmostEqual(parse_duration_ms("1min 2.5s"), 62500.0)
        self.assertAlmostEqual(parse_duration_ms("2h 1min 3s"), 7263000.0)
        with self.assertRaises(ParseError):
            parse_duration_ms("sin tiempo")

    def test_format_duration(self) -> None:
        self.assertEqual(format_duration(420), "420 ms")
        self.assertEqual(format_duration(3450), "3.45 s")
        self.assertEqual(format_duration(72300), "1 min 12.3 s")

    def test_parse_time_output_uefi_full(self) -> None:
        sample = (
            "Startup finished in 4.120s (firmware) + 1.810s (loader) + "
            "1.640s (kernel) + 3.420s (initrd) + 22.850s (userspace) = 33.840s\n"
            "graphical.target reached after 22.810s in userspace."
        )
        summary = parse_time_output(sample)
        self.assertAlmostEqual(summary.firmware_ms or 0, 4120.0)
        self.assertAlmostEqual(summary.loader_ms or 0, 1810.0)
        self.assertAlmostEqual(summary.kernel_ms or 0, 1640.0)
        self.assertAlmostEqual(summary.initrd_ms or 0, 3420.0)
        self.assertAlmostEqual(summary.userspace_ms or 0, 22850.0)
        self.assertAlmostEqual(summary.total_ms, 33840.0)
        self.assertAlmostEqual(summary.graphical_target_ms or 0, 22810.0)
        self.assertEqual(len(summary.phases), 5)

    def test_parse_time_output_bios_without_firmware_or_initrd(self) -> None:
        sample = "Startup finished in 1.500s (kernel) + 8.500s (userspace) = 10.000s"
        summary = parse_time_output(sample)
        self.assertIsNone(summary.firmware_ms)
        self.assertIsNone(summary.loader_ms)
        self.assertIsNone(summary.initrd_ms)
        self.assertAlmostEqual(summary.kernel_ms or 0, 1500.0)
        self.assertAlmostEqual(summary.userspace_ms or 0, 8500.0)
        self.assertEqual(len(summary.phases), 2)

    def test_parse_time_output_not_finished(self) -> None:
        with self.assertRaises(BootNotFinishedError):
            parse_time_output("Bootup is not yet finished (org.freedesktop.systemd1.Manager.FinishTimestampMonotonic=0).")

    def test_parse_blame_output(self) -> None:
        sample = "\n".join(
            [
                " 820ms systemd-udevd.service",
                "1min 2.100s NetworkManager-wait-online.service",
                "1.920s systemd-fsck@dev-disk-by\\x2duuid-abc.service",
            ]
        )
        items = parse_blame_output(sample)
        self.assertEqual(len(items), 3)
        self.assertEqual(items[0].unit, "NetworkManager-wait-online.service")
        self.assertAlmostEqual(items[0].duration_ms, 62100.0)
        self.assertEqual(items[-1].unit, "systemd-udevd.service")

    def test_parse_critical_chain_output(self) -> None:
        sample = "\n".join(
            [
                "The time when unit became active or started is printed after the \"@\" character.",
                "The time the unit took to start is printed after the \"+\" character.",
                "",
                "graphical.target @22.810s",
                "└─multi-user.target @22.805s",
                "  └─plymouth-quit-wait.service @10.690s +12.110s",
                "    |-network-online.target @19.890s",
                "      └─NetworkManager-wait-online.service @7.460s +12.430s",
            ]
        )
        nodes = parse_critical_chain_output(sample)
        self.assertEqual(len(nodes), 5)
        self.assertEqual(nodes[0].unit, "graphical.target")
        self.assertEqual(nodes[0].depth, 0)
        self.assertIsNone(nodes[0].delta_ms)
        self.assertEqual(nodes[2].unit, "plymouth-quit-wait.service")
        self.assertEqual(nodes[2].depth, 2)
        self.assertAlmostEqual(nodes[2].delta_ms or 0, 12110.0)
        self.assertEqual(nodes[4].unit, "NetworkManager-wait-online.service")
        self.assertEqual(nodes[4].depth, 4)

    def test_parse_systemctl_show(self) -> None:
        sample = "\n".join(
            [
                "Description=Network Manager Wait Online",
                "LoadState=loaded",
                "ActiveState=active",
                "SubState=exited",
                "UnitFileState=enabled",
                "FragmentPath=/usr/lib/systemd/system/NetworkManager-wait-online.service",
                "Wants=network.target",
                "WantedBy=network-online.target multi-user.target",
            ]
        )
        details = parse_systemctl_show("NetworkManager-wait-online.service", sample)
        self.assertEqual(details.description, "Network Manager Wait Online")
        self.assertEqual(details.unit_file_state, "enabled")
        self.assertEqual(details.wanted_by, ["network-online.target", "multi-user.target"])


if __name__ == "__main__":
    unittest.main()
