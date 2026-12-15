#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
NAME="el-analista"
VERSION="1.0.0"
TOPDIR="${1:-/tmp/rpmbuild-${NAME}}"

mkdir -p "${TOPDIR}"/{BUILD,BUILDROOT,RPMS,SOURCES,SPECS,SRPMS,tmp}

if git -C "${PROJECT_DIR}" rev-parse --verify HEAD >/dev/null 2>&1; then
    git -C "${PROJECT_DIR}" archive \
        --format=tar.gz \
        --prefix="${NAME}-${VERSION}/" \
        -o "${TOPDIR}/SOURCES/${NAME}-${VERSION}.tar.gz" \
        HEAD
else
    tar -czf "${TOPDIR}/SOURCES/${NAME}-${VERSION}.tar.gz" \
        --exclude=".git" \
        --exclude="__pycache__" \
        --exclude="*.pyc" \
        --exclude="dist" \
        --exclude="build" \
        --transform="s,^,${NAME}-${VERSION}/," \
        -C "${PROJECT_DIR}" .
fi

cp "${PROJECT_DIR}/el-analista.spec" "${TOPDIR}/SPECS/${NAME}.spec"

rpmbuild -ba \
    --define "_topdir ${TOPDIR}" \
    --define "_tmppath ${TOPDIR}/tmp" \
    "${TOPDIR}/SPECS/${NAME}.spec"

echo ""
echo "Paquetes generados en ${TOPDIR}:"
find "${TOPDIR}/SRPMS" "${TOPDIR}/RPMS" -type f -name "*.rpm" -print
