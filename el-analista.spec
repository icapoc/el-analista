Name:           el-analista
Version:        1.0.0
Release:        1%{?dist}
Summary:        Safe boot time diagnostics and optimization for Fedora Linux (systemd)

License:        MIT
URL:            https://github.com/icapoc/el-analista
Source0:        %{url}/archive/v%{version}/%{name}-%{version}.tar.gz

BuildArch:      noarch

BuildRequires:  python3-devel
BuildRequires:  python3-pip
BuildRequires:  python3-setuptools
BuildRequires:  pyproject-rpm-macros
BuildRequires:  desktop-file-utils
BuildRequires:  libappstream-glib

Requires:       python3
Requires:       python3-gobject
Requires:       gtk4
Requires:       libadwaita
Requires:       systemd
Requires:       polkit

%description
El Analista is a native GTK 4 + Libadwaita desktop application for Fedora Linux
Workstation that analyzes systemd boot timings (time, blame, and critical-chain),
evaluates the risk level of each service, and lets you safely disable or mask
non-essential units with one-click rollback.

%prep
%autosetup -n %{name}-%{version}

%build
%pyproject_wheel

%install
%pyproject_install
%pyproject_save_files analista_inicio

install -Dm0644 data/io.github.icapoc.ElAnalista.desktop \
    %{buildroot}%{_datadir}/applications/io.github.icapoc.ElAnalista.desktop
install -Dm0644 data/io.github.icapoc.ElAnalista.metainfo.xml \
    %{buildroot}%{_datadir}/metainfo/io.github.icapoc.ElAnalista.metainfo.xml
install -Dm0644 analista_inicio/icons/hicolor/scalable/apps/io.github.icapoc.ElAnalista.svg \
    %{buildroot}%{_datadir}/icons/hicolor/scalable/apps/io.github.icapoc.ElAnalista.svg

%check
desktop-file-validate %{buildroot}%{_datadir}/applications/io.github.icapoc.ElAnalista.desktop
appstream-util validate-relax --nonet %{buildroot}%{_datadir}/metainfo/io.github.icapoc.ElAnalista.metainfo.xml
%{python3} -m unittest discover -s tests -v

%files -f %{pyproject_files}
%license LICENSE
%doc README.md
%{_bindir}/el-analista
%{_datadir}/applications/io.github.icapoc.ElAnalista.desktop
%{_datadir}/metainfo/io.github.icapoc.ElAnalista.metainfo.xml
%{_datadir}/icons/hicolor/scalable/apps/io.github.icapoc.ElAnalista.svg

%changelog
* Tue Dec 15 2026 icapoc <icapoc@users.noreply.github.com> - 1.0.0-1
- Initial 1.0.0 release of El Analista for Fedora Linux
