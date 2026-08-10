# Native compatibility verification

Run from PowerShell in this clone:

```powershell
.dockerree-threadedun.ps1
```

This builds CPython 3.14 with `--disable-gil`, builds a local wheel, verifies
the `cp314t` tag, imports `_sctp`, checks `sys._is_gil_enabled()` before and
after import/socket operations, and runs the two-independent-worker smoke.
The wheel, SHA-256, `file`, `readelf`, and `ldd` output are emitted under
`artifacts\free-threaded`.

The regular CPython 3.14 lane uses the same source and tests:

```powershell
.dockerree-threadedun.ps1 -Regular
```

It proves that the multi-phase initialization path remains valid when the
interpreter is built with the normal GIL. `libsctp1` is the runtime boundary;
`libsctp-dev` and the compiler are builder-only.
