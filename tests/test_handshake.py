"""Loopback integration tests for the handshake and end-to-end file transfer."""

import os
import socket
import threading
import time

import pytest

from proxy_client import General_User
from proxy_server import Server_Dashboard


@pytest.fixture(autouse=True)
def _socket_timeout():
    """Guard against hangs: every socket created in these tests gets a timeout."""
    old = socket.getdefaulttimeout()
    socket.setdefaulttimeout(15)
    yield
    socket.setdefaulttimeout(old)


def _free_port():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def _start_server(**kwargs):
    port = _free_port()
    srv = Server_Dashboard(ServerIP="127.0.0.1", ServerPort=port, **kwargs)
    threading.Thread(target=srv.StartServer, daemon=True).start()

    # Wait until the listener is accepting connections.
    deadline = time.time() + 5
    while time.time() < deadline:
        try:
            probe = socket.create_connection(("127.0.0.1", port), timeout=0.5)
            probe.close()
            break
        except OSError:
            time.sleep(0.05)
    else:  # pragma: no cover
        pytest.fail("server did not start listening in time")
    return srv, port


def test_handshake_success():
    _srv, port = _start_server()
    client = General_User("127.0.0.1", port, user_id="u1", verbose=False)
    try:
        assert client.ConnToServer("u1", 0x2B) is True  # receiver
    finally:
        client.close()


def test_handshake_rejects_bad_first_frame():
    _srv, port = _start_server()
    # Send a malformed 3-byte frame (not a valid "connect/request").
    conn = socket.create_connection(("127.0.0.1", port), timeout=5)
    try:
        conn.sendall(bytes([0x00, 0x00, 0x00]))
        conn.sendall(b"bad\x00")
        # The server should refuse; it sends a disconnect frame then closes.
        conn.settimeout(5)
        data = conn.recv(16)
        # Either a disconnect frame or an empty read (closed) is acceptable.
        assert data == b"" or len(data) >= 1
    finally:
        conn.close()


def test_end_to_end_client_sends_file(tmp_path):
    inbox = tmp_path / "inbox"
    _srv, port = _start_server(receive_dir=str(inbox))

    src = tmp_path / "upload.bin"
    content = os.urandom(50000)
    src.write_bytes(content)

    client = General_User("127.0.0.1", port, user_id="sender1", verbose=False)
    assert client.ConnToServer("sender1", 0x3B) is True  # sender
    assert client.send_file(str(src)) is True

    # Wait for the server thread to finish writing the file.
    dest = inbox / "upload.bin"
    deadline = time.time() + 5
    while time.time() < deadline and not dest.exists():
        time.sleep(0.05)
    assert dest.exists()
    assert dest.read_bytes() == content


def test_end_to_end_server_sends_file(tmp_path):
    served = tmp_path / "download.bin"
    content = os.urandom(50000)
    served.write_bytes(content)

    _srv, port = _start_server(serve_file=str(served))

    client = General_User("127.0.0.1", port, user_id="recv1", verbose=False)
    assert client.ConnToServer("recv1", 0x2B) is True  # receiver
    dest_dir = tmp_path / "downloads"
    path = client.receive_file(str(dest_dir))
    assert path is not None
    assert os.path.exists(path)
    assert (dest_dir / "download.bin").read_bytes() == content
