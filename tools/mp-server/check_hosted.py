# /// script
# requires-python = ">=3.11"
# dependencies = ["websockets>=15,<17"]
# ///
"""Two real clients. Test an owned relay; never print invitations or session credentials."""
from contextlib import ExitStack
import ipaddress
import json
import os
import socket
import statistics
import sys
from time import monotonic, sleep
from urllib.parse import urlsplit

from websockets.sync.client import connect

BUILD = "desktop-v1-desktop-26.r8-fedcba0012345678"


def send(ws, kind, **data):
    ws.send(json.dumps(dict(type=kind, protocolVersion="3", simulationBuild=BUILD, **data)))


def wait(ws, kind, condition=lambda msg: True):
    deadline = monotonic() + 15
    while monotonic() < deadline:
        msg = json.loads(ws.recv(timeout=max(.1, deadline - monotonic())))
        if msg["type"] == "error":
            raise ValueError("Relay rejected the operation")
        if msg["type"] == kind and condition(msg):
            return msg
    raise TimeoutError(kind)


def test(url, edge):
    target = urlsplit(url)
    # For a public measurement connect to the public edge rather than resolving
    # through MagicDNS. websockets keeps the original Host, SNI and TLS validation.
    if edge == "private":
        if target.scheme != "wss" or not (target.hostname or "").endswith(".ts.net"):
            raise ValueError("A private overlay check requires the configured TLS domain")
        edge = None
    elif edge:
        if target.scheme != "wss" or not ipaddress.ip_address(edge).is_global:
            raise ValueError("An external test requires WSS and a public edge")
    elif target.scheme != "ws" or target.hostname != "127.0.0.1":
        raise ValueError("For local checks use a loopback tunnel")
    handshakes = []
    with ExitStack() as stack:
        def player():
            before = monotonic()
            sock = None
            if edge:
                sock = stack.enter_context(socket.create_connection((edge, target.port or 443), timeout=12))
                sock.settimeout(None)
            ws = stack.enter_context(connect(url, sock=sock, proxy=None, compression=None,
                                             open_timeout=15, close_timeout=3))
            assert wait(ws, "welcome")["serverVersion"] == "3+field8"
            handshakes.append(round(1000 * (monotonic() - before)))
            return ws

        host = player()
        samples = []
        for seq in range(20):
            before = monotonic()
            send(host, "ping", sentAt=seq)
            assert wait(host, "pong")["sentAt"] == seq
            samples.append(round((monotonic() - before) * 1000, 1))
            sleep(.12)
        print(json.dumps(dict(public=bool(edge), rttMs=statistics.median(samples),
                              p95Ms=sorted(samples)[18], maxMs=max(samples), n=len(samples))), flush=True)
        send(host, "create_room", seatCount=2, playerName="Host",
             config=dict(templateId="blackwood_pass", seed=1000, reconnectGraceSec=30))
        room = wait(host, "room_state")["room"]["roomCode"]
        guest = player()
        send(guest, "join_room", roomCode=room, playerName="Guest")
        assert wait(guest, "room_state")["yourSeatIndex"] == 1
        send(guest, "update_seat", seatIndex=1, ready=True)
        wait(host, "room_state", lambda m: m["room"]["seats"][1]["ready"])
        send(host, "start_match")
        assert wait(host, "match_started")["room"]["phase"] == "playing"
        initial = wait(guest, "match_started")
        guest.close()
        restored = player()
        send(restored, "reconnect_room", roomCode=room, reconnectToken=initial["reconnectToken"])
        result = wait(restored, "reconnect_snapshot")
        assert result["yourSeatIndex"] == 1 and result["room"]["roomCode"] == room
        assert result["yourClientId"] == initial["yourClientId"]
        send(restored, "leave_room")
        send(host, "leave_room")
        print(json.dumps(dict(create=True, join=True, start=True, reconnect=True, handshakeMs=handshakes)))


if __name__ == "__main__":
    try:
        test(os.environ["EMPIRE_TEST_URL"], os.environ.get("EMPIRE_TEST_EDGE"))
    except Exception as error:
        print("Relay check failed:", type(error).__name__, "at line", end=" ", file=sys.stderr)
        trace = error.__traceback__
        while trace:
            if trace.tb_frame.f_code.co_filename == __file__:
                print(trace.tb_lineno, end=" ", file=sys.stderr)
            trace = trace.tb_next
        sys.exit("without logging room details")
