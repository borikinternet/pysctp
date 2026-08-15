"""Test-only SCTP peer used by the legacy connection examples."""

from __future__ import annotations

import socket
import threading
from dataclasses import dataclass, field
from typing import Any

import pytest
import sctp


@dataclass
class SctpTestPeer:
    """A bounded in-process SCTP TCP-style peer for one test."""

    listener: Any
    endpoint: tuple[str, int]
    stop_event: threading.Event
    ready_event: threading.Event
    thread: threading.Thread
    received: list[bytes] = field(default_factory=list)
    errors: list[BaseException] = field(default_factory=list)

    def close(self) -> None:
        self.stop_event.set()
        try:
            self.listener.close()
        except OSError:
            pass
        self.thread.join(timeout=2.0)
        if self.thread.is_alive():
            raise AssertionError("SCTP test peer did not stop during teardown")


def _serve(peer: SctpTestPeer) -> None:
    accepted = None
    try:
        peer.listener.settimeout(0.1)
        peer.listener.listen(1)
        peer.ready_event.set()
        while not peer.stop_event.is_set():
            try:
                accepted, _ = peer.listener.accept()
                accepted.settimeout(0.25)
                break
            except (TimeoutError, BlockingIOError):
                continue

        if accepted is None:
            return

        while not peer.stop_event.is_set():
            try:
                _from_addr, flags, payload, _notification = accepted.sctp_recv(4096)
            except (TimeoutError, BlockingIOError):
                continue
            if flags & getattr(sctp, "MSG_NOTIFICATION", 32768):
                continue
            if not payload:
                return
            message = bytes(payload)
            peer.received.append(message)
            accepted.sctp_send(message)
            return
    except BaseException as exc:  # surfaced by fixture teardown
        if not peer.stop_event.is_set():
            peer.errors.append(exc)
        peer.ready_event.set()
    finally:
        if accepted is not None:
            try:
                accepted.close()
            except OSError:
                pass


@pytest.fixture
def sctp_test_peer() -> SctpTestPeer:
    listener = sctp.sctpsocket_tcp(socket.AF_INET)
    listener.bind(("127.0.0.1", 0))
    endpoint = listener.getsockname()
    peer = SctpTestPeer(
        listener=listener,
        endpoint=(str(endpoint[0]), int(endpoint[1])),
        stop_event=threading.Event(),
        ready_event=threading.Event(),
        thread=threading.Thread(target=lambda: _serve(peer), name="pysctp-test-peer", daemon=True),
    )
    peer.thread.start()
    if not peer.ready_event.wait(timeout=2.0):
        peer.close()
        raise AssertionError("SCTP test peer did not become ready")
    if peer.errors:
        error = peer.errors[0]
        peer.close()
        raise AssertionError("SCTP test peer failed during startup") from error
    try:
        yield peer
    finally:
        peer.close()
        if peer.errors:
            raise AssertionError("SCTP test peer failed") from peer.errors[0]
