# DT-1-002 native audit

The fork keeps the public `sctp` API and the existing `SctpCarrier` ownership
model: native sockets remain owned by their Python wrapper and are not shared
between the SS7 and Diameter worker lanes.

## Initialization decision

`_sctp.c` now uses CPython multi-phase initialization:

- `PyModuleDef_Slot` contains `Py_mod_exec`; the execution function creates the
  per-module `_sctp.Error` object and owns its reference in `module_state`.
- CPython 3.13+ builds additionally contain
  `Py_mod_gil/Py_MOD_GIL_NOT_USED`, guarded by `PY_VERSION_HEX`, which prevents
  a free-threaded interpreter from enabling the GIL during import.
- The init function returns `PyModuleDef_Init(&moduledef)`. The old
  single-phase `PyModule_Create` path is removed. This avoids the unstable
  `PyUnstable_Module_SetGIL` API and is supported by both regular and
  free-threaded CPython 3.14 builds.

## State and concurrency audit

- Mutable Python state is limited to `module_state.error`, which is per module
  instance and visited/cleared by the module GC hooks.
- `_constants` is read-only after this patch. There are no C-level caches,
  callback function pointers, borrowed Python references retained across calls,
  or shared socket handles in the extension.
- `Py_BEGIN_ALLOW_THREADS` is used only around blocking `sctp_sendmsg` and
  `sctp_recvmsg` calls. No Python C API is called in those regions; Python
  objects are created only after `Py_END_ALLOW_THREADS`.
- Temporary raw receive storage uses `malloc`/`free`, not the Python object
  allocator. It is freed on both the native error path and the success path.
- The focused smoke test checks import, native error returns, socket option
  calls, and two concurrent worker-like carriers with independent sockets.

DT-1-001 (`SCTP_SEND_FAILED`/`SCTP_REMOTE_ERROR` payload handling) is not part
of this patch and remains a separate work item.
