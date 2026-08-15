#!/usr/bin/env python
"""Remote-peer SCTP connection example.

The command-line entry point keeps the historical explicit remote host/port
contract.  Pytest uses the managed in-process peer and never connects during
module collection.
"""

import socket
import time
from optparse import OptionParser

import _sctp
from sctp import FLAG_NOTIFICATION, sctpsocket_tcp


PAYLOAD = b"ABCDEF: TEST SUCCEEDED (test_remote_cnx.py (C) 2009 Philippe Langlois)\n\\l"


def run_client(server: str, tcpport: int, localport: int = 0) -> bytes:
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
        if localport != 0:
            print("Binding...")
            tcp.bind(("", localport))
        tcp.connect(saddr)
        tcp.sctp_send(PAYLOAD)
        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline:
            try:
                _fromaddr, flags, msgret, _notification = tcp.sctp_recv(1000)
            except (TimeoutError, BlockingIOError):
                continue
            print(f"\tMsg arrived, flag {flags}")
            if flags & FLAG_NOTIFICATION:
                raise Exception("We did not subscribe to receive notifications!")
            print(msgret)
            if msgret == PAYLOAD:
                return bytes(msgret)
        raise TimeoutError("SCTP test peer did not echo remote payload")
    finally:
        tcp.close()


def test_remote_connection(sctp_test_peer) -> None:
    assert run_client(*sctp_test_peer.endpoint) == PAYLOAD


def _parse_options():
    parser = OptionParser()
    parser.add_option(
        "-H",
        "--host",
        dest="server",
        help="connect to HOST",
        action="store",
        metavar="HOST",
        default="10.37.129.140",
    )
    parser.add_option(
        "-P",
        "--port",
        dest="tcpport",
        help="connect to PORT",
        action="store",
        metavar="PORT",
        type="int",
        default=10000,
    )
    parser.add_option(
        "-p",
        "--localport",
        dest="localport",
        help="connect from local PORT",
        action="store",
        metavar="PORT",
        type="int",
        default=0,
    )
    parser.add_option(
        "-q",
        "--quiet",
        action="store_false",
        dest="verbose",
        default=True,
        help="don't print status messages to stdout",
    )
    return parser.parse_args()[0]


if __name__ == "__main__":
    options = _parse_options()
    run_client(options.server, options.tcpport, options.localport)
