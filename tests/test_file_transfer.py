"""Loopback tests for the length-prefixed file transfer over socket.socketpair."""

import os
import socket
import threading

import pytest

import file_transfer


def _run(func, *args):
    """Run ``func`` in a daemon thread and return a container for its result."""
    box = {}

    def target():
        try:
            box["result"] = func(*args)
        except Exception as exc:  # pragma: no cover - surfaced via box
            box["error"] = exc

    t = threading.Thread(target=target, daemon=True)
    t.start()
    return t, box


def test_send_recv_roundtrip(tmp_path):
    src = tmp_path / "payload.bin"
    content = os.urandom(200000)  # larger than one chunk
    src.write_bytes(content)

    dest_dir = tmp_path / "out"

    a, b = socket.socketpair()
    a.settimeout(10)
    b.settimeout(10)
    try:
        recv_thread, recv_box = _run(file_transfer.recv_file, b, str(dest_dir))
        ok = file_transfer.send_file(a, str(src))
        recv_thread.join(timeout=10)

        assert "error" not in recv_box, recv_box.get("error")
        assert ok is True
        dest_path = recv_box["result"]
        assert os.path.basename(dest_path) == "payload.bin"
        assert (dest_dir / "payload.bin").read_bytes() == content
    finally:
        a.close()
        b.close()


def test_empty_file(tmp_path):
    src = tmp_path / "empty.txt"
    src.write_bytes(b"")
    dest_dir = tmp_path / "out"

    a, b = socket.socketpair()
    a.settimeout(10)
    b.settimeout(10)
    try:
        recv_thread, recv_box = _run(file_transfer.recv_file, b, str(dest_dir))
        ok = file_transfer.send_file(a, str(src))
        recv_thread.join(timeout=10)
        assert ok is True
        assert (dest_dir / "empty.txt").read_bytes() == b""
    finally:
        a.close()
        b.close()


def test_send_missing_file(tmp_path):
    a, b = socket.socketpair()
    try:
        with pytest.raises(FileNotFoundError):
            file_transfer.send_file(a, str(tmp_path / "nope.bin"))
    finally:
        a.close()
        b.close()


def test_bad_magic(tmp_path):
    a, b = socket.socketpair()
    a.settimeout(10)
    b.settimeout(10)
    try:
        a.sendall(b"XXXX")
        with pytest.raises(ValueError):
            file_transfer.recv_file(b, str(tmp_path / "out"))
    finally:
        a.close()
        b.close()
