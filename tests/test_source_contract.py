"""Static checks for the DT-1-002 native initialization contract."""

from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "_sctp.c"


def main() -> None:
    source = SOURCE.read_text(encoding="utf-8")
    assert "PyModule_Create(" not in source
    assert "PyModuleDef_Init(&moduledef)" in source
    assert "{Py_mod_exec, _sctp_exec}" in source
    assert "{Py_mod_gil, Py_MOD_GIL_NOT_USED}" in source
    assert "#if PY_VERSION_HEX >= 0x030D0000" in source
    assert "static const ktuple _constants[]" in source
    print("DT-1-002 source contract passed")


if __name__ == "__main__":
    main()
