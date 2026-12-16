# El Analista

Native desktop application for **Fedora Linux Workstation** (**GTK 4 + Libadwaita**) to diagnose slow `systemd` boot services and safely optimize startup times with reversible changes.

## Screenshots

### Summary (Light & Dark)

| Light Mode | Dark Mode |
| :---: | :---: |
| ![Summary Light](docs/screenshots/summary-light.png) | ![Summary Dark](docs/screenshots/summary-dark.png) |

### Services (Light & Dark)

| Light Mode | Dark Mode |
| :---: | :---: |
| ![Services Light](docs/screenshots/services-light.png) | ![Services Dark](docs/screenshots/services-dark.png) |

## Features

- **Visual boot summary**: measures `firmware`, `loader`, `kernel`, `initrd`, and `userspace` via `systemd-analyze time`, with a proportional phase bar and comparison against the previous boot.
- **Curated Fedora Linux risk assessment**: classifies services (`Safe to optimize`, `Caution`, `Critical`, `Unclassified`) with Fedora-specific explanations and advice (such as `NetworkManager-wait-online.service`, `plymouth-quit-wait.service`, and `akmods.service`).
- **Safe actions with confirmation**: `Disable`, `Enable`, `Mask`, and `Unmask` units via PolicyKit (`pkexec`) while blocking essential system services (`gdm.service`, `dbus-broker.service`, `systemd-udevd.service`, devices, mounts, etc.).
- **Critical chain viewer**: highlights the sequential dependency chain that delayed `graphical.target`.
- **Change history & one-click revert**: stores every change in `~/.local/share/analista-inicio/history.json` for instant rollback and saves per-`boot_id` snapshots to track improvements across reboots.
- **Bilingual UI (English / Spanish)**: automatically adapts to your system locale (`LANG` / `LC_MESSAGES`).
- **Demo mode (`--demo`)**: explore the full interface with realistic simulated Fedora Workstation data even when `systemd` is unavailable.

## Requirements

Uses only the Python 3 standard library and system bindings pre-installed on Fedora Workstation (`python3-gobject`, `gtk4`, `libadwaita`, `systemd`, `polkit`). No virtual environment or external `pip` packages required.

## Installation (Fedora Copr)

```bash
sudo dnf copr enable icapoc/el-analista
sudo dnf install el-analista
```

## Running from source

Analyze your current Fedora system:

```bash
python3 run.py
```

Run in demo mode:

```bash
python3 run.py --demo
```

Install local GNOME desktop launcher & icon:

```bash
./install-desktop.sh
```

To uninstall the local launcher:

```bash
./install-desktop.sh --uninstall
```

## Building RPM packages locally

```bash
./scripts/build-rpm.sh
```

## Running tests

```bash
python3 -m unittest discover -s tests -v
```

## Credits

- Author: **icapoc**
- GitHub: <https://github.com/icapoc>
- Fedora Copr: <https://copr.fedorainfracloud.org/coprs/icapoc/>
- License: MIT
