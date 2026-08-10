"""Native smoke test for regular and free-threaded CPython builds.

This deliberately models two independent carriers: each worker owns its own
Python SCTP wrapper and underlying native socket. No socket is shared between
threads, matching the SS7/Diameter carrier ownership contract.
"""

from __future__ import annotations

import argparse
import json
import socket
import sys
import sysconfig
import threading
import traceback


def check_interpreter(require_free_threaded: bool, require_regular: bool) -> dict[str, object]:
    if sys.version_info[:2] != (3, 14):
        raise AssertionError(f"expected CPython 3.14, got {sys.version}")
    if not hasattr(sys, "_is_gil_enabled"):
        raise AssertionError("target interpreter has no sys._is_gil_enabled()")
    gil_enabled = bool(sys._is_gil_enabled())
    soabi = sysconfig.get_config_var("SOABI") or ""
    gil_build = sysconfig.get_config_var("Py_GIL_DISABLED")
    if require_free_threaded:
        if gil_enabled:
            raise AssertionError("GIL was enabled before native import")
        if "314t" not in soabi or str(gil_build) != "1":
            raise AssertionError(f"not a free-threaded CPython build: SOABI={soabi!r}, Py_GIL_DISABLED={gil_build!r}")
    if require_regular and not gil_enabled:
        raise AssertionError("regular CPython unexpectedly reports a disabled GIL")
    return {"version": sys.version, "soabi": soabi, "gil_enabled": gil_enabled, "Py_GIL_DISABLED": gil_build}


def check_module_and_errors(require_free_threaded: bool) -> dict[str, object]:
    import _sctp

    if require_free_threaded and sys._is_gil_enabled():
        raise AssertionError("importing _sctp enabled the GIL")
    assert _sctp.getconstant("IPPROTO_SCTP") == 132
    assert _sctp._sockaddr_test(("127.0.0.1", 2905))[3] == ("127.0.0.1", 2905)

    try:
        _sctp.error_out()
    except Exception as error:
        if type(error).__name__ != "Error" or type(error).__module__ != "_sctp":
            raise AssertionError(f"unexpected module-state exception: {error!r}") from error
    else:
        raise AssertionError("error_out unexpectedly succeeded")

    # These calls exercise the native error returns and temporary references.
    try:
        _sctp.sctp_send_msg(-1, b"payload", ("", 0), 0, 0, 0, 0, 0)
    except (OSError, IOError):
        pass
    else:
        raise AssertionError("invalid send unexpectedly succeeded")
    try:
        _sctp.sctp_recv_msg(-1, 64)
    except (OSError, IOError):
        pass
    else:
        raise AssertionError("invalid receive unexpectedly succeeded")
    return {"module": _sctp.__file__, "constant": _sctp.getconstant("IPPROTO_SCTP")}


def worker_probe(worker_name: str, barrier: threading.Barrier) -> dict[str, object]:
    import _sctp
    import sctp

    carrier_socket = sctp.sctpsocket_tcp(socket.AF_INET)
    try:
        barrier.wait()
        carrier_socket.events.clear()
        carrier_socket.events.data_io = 1
        events = carrier_socket._get_events()
        if not events["_data_io"]:
            raise AssertionError(f"{worker_name}: data_io event was not enabled")

        # Exercise a non-blocking native socket operation on this worker's
        # private socket. No association is required for this error path.
        carrier_socket.setblocking(False)
        try:
            _sctp.sctp_recv_msg(carrier_socket.fileno(), 64)
        except (OSError, IOError):
            pass
        else:
            raise AssertionError(f"{worker_name}: receive unexpectedly succeeded")
        return {"worker": worker_name, "fd": carrier_socket.fileno(), "events": events}
    finally:
        carrier_socket.close()


def check_worker_like_concurrency() -> list[dict[str, object]]:
    barrier = threading.Barrier(2)
    results: list[dict[str, object] | None] = [None, None]
    failures: list[str] = []

    def run(index: int) -> None:
        try:
            results[index] = worker_probe(("ss7", "diameter")[index], barrier)
        except BaseException:
            failures.append(traceback.format_exc())

    threads = [threading.Thread(target=run, args=(index,)) for index in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    if failures:
        raise AssertionError("worker-like concurrency failed:\n" + "\n".join(failures))
    return [result for result in results if result is not None]


def main() -> None:
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--require-free-threaded", action="store_true")
    group.add_argument("--require-regular", action="store_true")
    args = parser.parse_args()

    evidence = {"interpreter": check_interpreter(args.require_free_threaded, args.require_regular)}
    evidence["native"] = check_module_and_errors(args.require_free_threaded)
    if args.require_free_threaded and sys._is_gil_enabled():
        raise AssertionError("GIL was re-enabled after module checks")
    evidence["workers"] = check_worker_like_concurrency()
    if args.require_free_threaded and sys._is_gil_enabled():
        raise AssertionError("GIL was re-enabled after worker checks")
    print(json.dumps(evidence, sort_keys=True))
    print("native compatibility smoke passed")


if __name__ == "__main__":
    main()
