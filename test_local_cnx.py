#!/usr/bin/env python
"""Client-side SCTP connection example.

The command-line example still expects an operator-managed peer.  The pytest
entry point uses the managed in-process peer fixture instead, so collection has
no network side effects.
"""

import socket
import time

import _sctp
from sctp import FLAG_NOTIFICATION, sctpsocket_tcp


client = "127.0.0.1"
server = "127.0.0.1"
tcpport = 10000
PAYLOAD = b"ABCDEF: TEST SUCCEEDED (test_local_cnx.py (C) 2009 Philippe Langlois)\n\\l"


def run_client(server: str, tcpport: int) -> bytes:
    if _sctp.getconstant("IPPROTO_SCTP") != 132:
        raise Exception("getconstant failed")
    tcp = sctpsocket_tcp(socket.AF_INET)
    try:
        saddr = (server, tcpport)
        print(f"TCP {saddr!r} ----------------------------------------------")
        tcp.initparams.max_instreams = 3
        tcp.initparams.num_ostreams = 3
        tcp.events.clear()
        tcp.events.data_io = 1
        tcp.settimeout(5.0)
        tcp.connect(saddr)
        tcp.sctp_send(PAYLOAD)
        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline:
            try:
                _fromaddr, flags, msgret, _notification = tcp.sctp_recv(1000)
            except (TimeoutError, BlockingIOError):
                continue
            print(f" Msg arrived, flag {flags}")
            if flags & FLAG_NOTIFICATION:
                raise Exception("We did not subscribe to receive notifications!")
            print(msgret)
            if msgret == PAYLOAD:
                return bytes(msgret)
        raise TimeoutError("SCTP test peer did not echo local payload")
    finally:
        tcp.close()


def test_local_connection(sctp_test_peer) -> None:
    assert run_client(*sctp_test_peer.endpoint) == PAYLOAD


if __name__ == "__main__":
    run_client(server, tcpport)
