"""FileServer_Proxy client.

Holds the canonical ``General_User`` implementation. Import it as a module or
run this file directly to use the command-line client::

    python3 proxy_client.py --host <server-ip> --port 8000 --mode send --file ./Note.txt
"""

import argparse
import socket
import struct

from file_transfer import send_file, recv_file

# Application codes from the handshake table.
APP_RECEIVER = 0x2B  # client receives a file (server sends)
APP_SENDER = 0x3B    # client sends a file (server receives)


class General_User:
    def __init__(self, server_ip, server_port, destination_ip=None, destination_port=None, user_id="user", verbose=True):
        self.server_ip = server_ip
        self.server_port = server_port
        self.destination_ip = destination_ip
        self.destination_port = destination_port
        self.user_id = user_id
        self.verbose = verbose
        # Created fresh on each ConnToServer call so the object is reusable.
        self.client_socket = None

        self.client_control_codes = {

            # Connection Commands
            0xAA: "connect",
            0xFF: "disconnect",

            # User Types
            0x0A: "server",
            0x2A: "client",

            # User Applications
            0x2B: "receiver",
            0x3B: "sender",

            # User Statuses
            0x0C: "authorized access",
            0x1C: "unauthorized access",
            0x2C: "blocked User",
            0x3C: "request",
            0x4C: "approved",
            0x5C: "rejected",
            0x6C: "accepted",

            # Connection Statuses
            0x0D: "Connection established",
            0x1D: "Connection lost",
            0x2D: "Network unreachable",
            0x3D: "Connection refused by server",
            0x4D: "Protocol error",
            0x5D: "Server disconnected",
            0x7D: "Client disconnected",
            0x8D: "Connection timeout",
            0x9D: "Network error",

            # Network Statuses
            0x0E: "Server not responding",
            0x2E: "Client not responding",
            0x3E: "Connection reset",
            0x4E: "Connection closed",
            0x5E: "Connection failed",
            0x6E: "Connection refused",

            # Server File Operations
            0x05: "File saved",
            0x06: "File not saved",
            0x07: "File updated",
            0x08: "File not updated",
            0x09: "File transfer successful",
            0x10: "File transfer failed",

            # File Errors
            0x20: "Invalid file type",
            0x21: "Insufficient storage space",
            0x22: "File already exists",

        }

    def log_info(self, message):
        if self.verbose:
            print(message)

    def _recv_exact(self, n):
        """Read exactly ``n`` bytes from the server (handles TCP fragmentation).

        A plain ``recv(n)`` may return a short read even for an ``n``-byte frame,
        so this loops until ``n`` bytes arrive, returning fewer only on EOF so
        callers can still treat a truncated frame as a protocol error.
        """
        buf = bytearray()
        while len(buf) < n:
            chunk = self.client_socket.recv(n - len(buf))
            if not chunk:  # server closed
                break
            buf.extend(chunk)
        return bytes(buf)

    def find_key_by_value(self, dict, value):
        for key, val in dict.items():
            if val == value:
                return key
        return None

    def find_value_by_key(self, dict, key):
        for k, value in dict.items():
            if k == key:
                return value
        return None

    def ConnToServer(self, user_id, user_applications):
        """Perform the 3-byte handshake with the server.

        Returns True when the handshake completes successfully, otherwise False.
        Leaves ``self.client_socket`` open and connected on success so a caller
        can follow up with :meth:`send_file` / :meth:`receive_file`.
        """
        # Create a fresh socket every call so the object can reconnect after
        # an earlier failure closed the previous socket.
        self.client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            # Step 1: Establish a connection to the server
            self.client_socket.connect((self.server_ip, self.server_port))
            self.log_info(f"[[35m*[0m] Connecting to the server at {self.server_ip}:{self.server_port}")

            # Step 2: Transmit the initial 3-byte user request
            # Command: Connect (0xAA), User Type: Client (0x2A), Status: Request (0x3C)
            init_request = struct.pack("BBB", 0xAA, 0x2A, 0x3C)
            self.client_socket.send(init_request)

            # Step 3: Transmit the user ID (null-terminated)
            self.client_socket.send(user_id.encode('utf-8') + b'\x00')

            # Step 4: Receive the server's response for the user request
            server_response = self._recv_exact(3)
            if len(server_response) < 3:
                self.log_info(f"[[31m![0m] Invalid response length. Received {len(server_response)} bytes.")
                self.client_socket.close()
                return False

            user_status, server_type, client_type = struct.unpack("BBB", server_response)

            # Step 5: Validate the server's response for the user request (Step 4)
            if user_status == 0x6C and server_type == 0x0A and client_type == 0x2A:  # Accepted
                self.log_info("[[34m+[0m] Connection accepted")
            else:
                self.log_info(f"[[31m![0m] Unexpected response: User Status: {user_status}, Server Type: {server_type}, Client Type: {client_type}")
                self.client_socket.close()
                return False

            # Step 6: Transmit the initial 3-byte user application
            # Command: Status: Request (0x3C), User Type: Client (0x2A), User application either 0x2B or 0x3B
            app_request = struct.pack("BBB", 0x3C, 0x2A, user_applications)
            self.client_socket.send(app_request)

            # Step 7: Receive the server's response for the user application
            server_response = self._recv_exact(3)
            if len(server_response) < 3:
                self.log_info(f"[[31m![0m] Invalid response length. Received {len(server_response)} bytes.")
                self.client_socket.close()
                return False

            user_status, server_type, _user_applications = struct.unpack("BBB", server_response)

            # Step 8: Validate the server's response for the user application (Step 7)
            if user_status == 0x6C and server_type == 0x0A and _user_applications == user_applications:  # Accepted
                self.log_info("[[34m+[0m] Applications accepted")
            else:
                self.log_info(f"[[31m![0m] Unexpected response: User Status: {user_status}, Server Type: {server_type}, Application Type: {_user_applications}")
                self.client_socket.close()
                return False

            self.log_info("[[35m*[0m] Connection process completed successfully")
            return True

        except Exception as e:
            self.log_info(f"[[31m![0m] Error: {e}")
            if self.client_socket is not None:
                self.client_socket.close()
            return False

    def send_file(self, filepath):
        """Send ``filepath`` to the server over the established connection."""
        if self.client_socket is None:
            self.log_info("[[31m![0m] Not connected; call ConnToServer first.")
            return False
        try:
            ok = send_file(self.client_socket, filepath)
            self.log_info(
                f"[[34m+[0m] File sent: {filepath} "
                f"({'acknowledged' if ok else 'not acknowledged'})"
            )
            return ok
        except Exception as e:
            self.log_info(f"[[31m![0m] Error sending file: {e}")
            return False
        finally:
            self.close()

    def receive_file(self, dest_dir):
        """Receive a file from the server into ``dest_dir``."""
        if self.client_socket is None:
            self.log_info("[[31m![0m] Not connected; call ConnToServer first.")
            return None
        try:
            path = recv_file(self.client_socket, dest_dir)
            self.log_info(f"[[34m+[0m] File received -> {path}")
            return path
        except Exception as e:
            self.log_info(f"[[31m![0m] Error receiving file: {e}")
            return None
        finally:
            self.close()

    def close(self):
        if self.client_socket is not None:
            try:
                self.client_socket.close()
            except OSError:
                pass


def _build_arg_parser():
    parser = argparse.ArgumentParser(description="FileServer_Proxy client.")
    parser.add_argument("--host", default="127.0.0.1", help="Server IP (default: 127.0.0.1).")
    parser.add_argument("--port", type=int, default=8000, help="Server port (default: 8000).")
    parser.add_argument("--user-id", default="my_user", help="User ID sent during the handshake.")
    parser.add_argument("--mode", choices=["handshake", "send", "receive"], default="handshake",
                        help="What to do after connecting.")
    parser.add_argument("--file", default=None, help="File to send (with --mode send).")
    parser.add_argument("--dest-dir", default=".", help="Directory to save a received file (with --mode receive).")
    parser.add_argument("--quiet", action="store_true", help="Suppress console output.")
    return parser


def main(argv=None):
    args = _build_arg_parser().parse_args(argv)
    client = General_User(args.host, args.port, user_id=args.user_id, verbose=not args.quiet)

    application = APP_SENDER if args.mode == "send" else APP_RECEIVER
    if not client.ConnToServer(args.user_id, application):
        return 1

    if args.mode == "send":
        if not args.file:
            client.log_info("[[31m![0m] --file is required with --mode send.")
            client.close()
            return 1
        client.send_file(args.file)
    elif args.mode == "receive":
        client.receive_file(args.dest_dir)
    else:
        client.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
