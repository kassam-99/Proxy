"""Length-prefixed file transfer helpers for the FileServer_Proxy project.

These functions implement the file-transfer stage that runs *after* the
custom 3-byte binary handshake (see ServerHandler.verify_connection /
General_User.ConnToServer). They are deliberately transport-agnostic: they
operate on any connected ``socket.socket`` (including one half of
``socket.socketpair()``), which makes them easy to unit-test.

Wire format (network byte order, big-endian)::

    MAGIC        4 bytes   b"FT01"
    name_len     2 bytes   unsigned short (!H)  - length of the file name
    name         N bytes   UTF-8 encoded base file name
    size         8 bytes   unsigned long long (!Q) - payload size in bytes
    payload      size bytes  raw file contents

After the payload is fully received, the receiver sends back a single
status byte:

    0x09  STATUS_OK    - file transfer successful
    0x10  STATUS_FAIL  - file transfer failed

The sender reads that byte and returns ``True``/``False`` accordingly.
"""

import os
import struct

MAGIC = b"FT01"

# Status codes mirror the file-operation codes in proxy_client.py's
# client_control_codes table.
STATUS_OK = 0x09    # "File transfer successful"
STATUS_FAIL = 0x10  # "File transfer failed"

_CHUNK_SIZE = 65536


def _recv_exact(sock, n):
    """Receive exactly ``n`` bytes from ``sock`` or raise ConnectionError."""
    buf = bytearray()
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise ConnectionError("peer closed during transfer")
        buf.extend(chunk)
    return bytes(buf)


def send_file(sock, filepath):
    """Send ``filepath`` over ``sock`` using the length-prefixed protocol.

    Returns True if the receiver acknowledged success, False otherwise.
    Raises FileNotFoundError if ``filepath`` does not exist.
    """
    if not os.path.isfile(filepath):
        raise FileNotFoundError(filepath)

    name_bytes = os.path.basename(filepath).encode("utf-8")
    if len(name_bytes) > 0xFFFF:
        raise ValueError("file name too long")
    size = os.path.getsize(filepath)

    header = MAGIC + struct.pack("!H", len(name_bytes)) + name_bytes + struct.pack("!Q", size)
    sock.sendall(header)

    with open(filepath, "rb") as f:
        remaining = size
        while remaining > 0:
            chunk = f.read(min(_CHUNK_SIZE, remaining))
            if not chunk:
                break
            sock.sendall(chunk)
            remaining -= len(chunk)

    ack = _recv_exact(sock, 1)
    return ack[0] == STATUS_OK


def recv_file(sock, dest_dir):
    """Receive a file over ``sock`` into ``dest_dir``.

    Returns the absolute path of the written file. Sends a status byte back
    to the sender (STATUS_OK on success, STATUS_FAIL on failure).
    Raises ValueError on a malformed header.
    """
    os.makedirs(dest_dir, exist_ok=True)

    magic = _recv_exact(sock, 4)
    if magic != MAGIC:
        raise ValueError(f"invalid transfer magic: {magic!r}")

    (name_len,) = struct.unpack("!H", _recv_exact(sock, 2))
    filename = _recv_exact(sock, name_len).decode("utf-8")
    (size,) = struct.unpack("!Q", _recv_exact(sock, 8))

    # basename() guards against path-traversal in the received name.
    dest_path = os.path.abspath(os.path.join(dest_dir, os.path.basename(filename)))

    try:
        with open(dest_path, "wb") as f:
            remaining = size
            while remaining > 0:
                chunk = sock.recv(min(_CHUNK_SIZE, remaining))
                if not chunk:
                    raise ConnectionError("peer closed during transfer")
                f.write(chunk)
                remaining -= len(chunk)
        sock.sendall(bytes([STATUS_OK]))
    except Exception:
        try:
            sock.sendall(bytes([STATUS_FAIL]))
        except OSError:
            pass
        raise

    return dest_path
