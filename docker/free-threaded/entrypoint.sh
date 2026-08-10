#!/bin/sh
set -eu

if [ "${FREE_THREADED}" = "1" ]; then
    PYTHON=/opt/python314t/bin/python3.14
    MODE=--require-free-threaded
else
    PYTHON=/opt/python314/bin/python3.14
    MODE=--require-regular
fi

mkdir -p /artifacts
"${PYTHON}" -m pip install --no-cache-dir --upgrade pip setuptools wheel
"${PYTHON}" -m pip wheel --no-deps --wheel-dir=/artifacts .
WHEEL=$(find /artifacts -maxdepth 1 -type f -name 'pysctp-*.whl' | sort | tail -n 1)
test -n "${WHEEL}"
"${PYTHON}" -m pip install --no-cache-dir --force-reinstall --no-index "${WHEEL}"
"${PYTHON}" tests/test_source_contract.py
"${PYTHON}" tests/test_native_compatibility.py "${MODE}"
EXTENSION=$("${PYTHON}" -c 'import _sctp; print(_sctp.__file__)')
printf 'wheel: %s\n' "${WHEEL}"
sha256sum "${WHEEL}"
file "${EXTENSION}"
readelf -d "${EXTENSION}"
ldd "${EXTENSION}"
