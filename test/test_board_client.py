"""Reconnection to the board, against a real local WebSocket server."""

import socket
import threading
import time

import websockets.sync.server

from departure.board.board_client import ReconnectingConnection
from departure.board.view_model import ViewModelWebSocket

# pylint: disable=attribute-defined-outside-init,protected-access


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def wait_for(condition, timeout=5):
    deadline = time.monotonic() + timeout
    while not condition():
        assert time.monotonic() < deadline, "timed out"
        time.sleep(0.01)


class FakeBoard:
    """Board server that acknowledges each message, like the Go server."""

    def __init__(self, port):
        self.received = []  # (connection number, message)
        self.connections = []
        self._server = websockets.sync.server.serve(self._handle, "127.0.0.1", port)
        threading.Thread(target=self._server.serve_forever, daemon=True).start()

    def _handle(self, ws):
        self.connections.append(ws)
        number = len(self.connections)
        for message in ws:
            self.received.append((number, message))
            ws.send(b"")

    def drop_connections(self):
        for ws in self.connections:
            ws.close()

    def stop(self):
        self.drop_connections()
        self._server.shutdown()


class TestReconnection:
    def setup_method(self):
        self.port = free_port()
        self.url = f"ws://127.0.0.1:{self.port}/board"
        self.board = None
        self.ws = ReconnectingConnection(self.url)
        self.renderer = ViewModelWebSocket(self.ws, row_height=10)

    def teardown_method(self):
        self.ws.close()
        if self.board:
            self.board.stop()

    def test_send_reconnects_after_connection_drops(self):
        self.board = FakeBoard(self.port)
        self.ws.connect()
        self.renderer.send_message([])
        assert [n for n, _ in self.board.received] == [1]

        self.board.drop_connections()
        wait_for(lambda: not self.ws.is_open())

        self.renderer.send_message([])
        assert [n for n, _ in self.board.received] == [1, 2]
        assert not self.renderer._send_failed

    def test_last_message_resent_when_board_comes_back(self):
        # board unreachable: the update fails, without raising
        self.renderer.send_message([])
        assert self.renderer._send_failed

        self.board = FakeBoard(self.port)
        self.renderer.resend_if_failed()
        assert len(self.board.received) == 1
        assert self.board.received[0][1] == self.renderer._last_message
        assert not self.renderer._send_failed

    def test_last_message_resent_when_connection_closed(self):
        # e.g. keepalive pings timed out, while the data hasn't changed
        self.board = FakeBoard(self.port)
        self.ws.connect()
        self.renderer.send_message([])
        self.board.drop_connections()
        wait_for(lambda: not self.ws.is_open())

        self.renderer.resend_if_failed()
        assert [n for n, _ in self.board.received] == [1, 2]

    def test_nothing_resent_when_all_is_well(self):
        self.board = FakeBoard(self.port)
        self.ws.connect()
        self.renderer.send_message([])

        self.renderer.resend_if_failed()
        assert len(self.board.received) == 1
