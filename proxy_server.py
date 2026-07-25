"""FileServer_Proxy server dashboard.

Holds the canonical ``Server_Dashboard`` implementation. Import it as a module
(it is fully unit-testable) or run this file directly to start the server::

    python3 proxy_server.py --host 0.0.0.0 --port 8000
"""

import argparse
import errno
import os
import socket
import threading

from ReportGenerator import Report_Generator
from ServerLogs import Logs
from ServerHandler import UserHandler
from file_transfer import send_file, recv_file


class Server_Dashboard(UserHandler):

    def __init__(self, ServerIP=None, ServerPort=None, maxHostgroup=10, verbose=False,
                 receive_dir=None, serve_file=None):
        super().__init__(ServerIP, ServerPort, maxHostgroup, verbose)
        self.verbose = verbose

        # Directory where files sent by clients ("sender" application) are stored,
        # and an optional file served to clients that use the "receiver" application.
        self.receive_dir = receive_dir or os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "received_files"
        )
        self.serve_file = serve_file

        self.Reporter = Report_Generator()
        self.Logger_server_Dashboard = Logs()

        self.Logger_server_Dashboard.LogEngine("FileServer_Proxy", "Server_Dashboard")

    def server_details(self):
        """Fetches and logs server details such as hostname, IP, and port."""
        try:
            host_name = socket.gethostname()
            if self.ServerIP is None:
                with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
                    sock.connect(('8.8.8.8', 80))  # Dummy IP to get the local IP
                    self.ServerIP = sock.getsockname()[0]

            if self.ServerPort is None:
                self.ServerPort = self.check_for_port('localhost', 8000, 8500)

            server_info = f"""
--------------------------------------------------------------------
[-] Hostname: {host_name}
[-] IP: {self.ServerIP}
[-] Port: {self.ServerPort}
[-] Share IP and port with the client
--------------------------------------------------------------------
"""
            self.Logger_server_Dashboard.print_and_log(server_info, message_type="info")

        except Exception as e:
            self.Logger_server_Dashboard.print_and_log(f"[[31m![0m] Unable to get Hostname and IP: {str(e)}", message_type="critical")

    def handle_file_transfer(self, ClientConn, ClientInfo, application):
        """Run the length-prefixed file transfer after a successful handshake.

        - "sender"   : the client sends a file, the server receives it.
        - "receiver" : the client wants a file, the server sends ``serve_file``.
        """
        try:
            if application == "sender":
                dest_path = recv_file(ClientConn, self.receive_dir)
                self.Logger_server_Dashboard.print_and_log(
                    f"[[34m+[0m] File received from {ClientInfo} -> {dest_path}",
                    message_type="info"
                )
            elif application == "receiver":
                if self.serve_file and os.path.isfile(self.serve_file):
                    ok = send_file(ClientConn, self.serve_file)
                    self.Logger_server_Dashboard.print_and_log(
                        f"[[34m+[0m] File sent to {ClientInfo} "
                        f"({'acknowledged' if ok else 'not acknowledged'}): {self.serve_file}",
                        message_type="info"
                    )
                else:
                    self.Logger_server_Dashboard.print_and_log(
                        f"[[31m![0m] No file configured to serve for receiver {ClientInfo}.",
                        message_type="warning"
                    )
            else:
                self.Logger_server_Dashboard.print_and_log(
                    f"[-] Application '{application}' does not involve a file transfer for {ClientInfo}.",
                    message_type="info"
                )
        except Exception as e:
            self.Logger_server_Dashboard.print_and_log(
                f"[[31m![0m] File transfer error with {ClientInfo}: {e}",
                message_type="error"
            )

    def ServerHandler(self, ClientConn, ClientInfo):
        """Handles the communication with the client and initiates file transfer."""
        negotiated_user_id = None
        try:
            # verify_connection returns (user_id, application) on success, or
            # False on failure. The negotiated values are passed directly rather
            # than read off shared state, so concurrent connections cannot cross
            # a client's transfer direction.
            result = self.verify_connection(ClientConn, ClientInfo)
            if result:
                negotiated_user_id, application = result
                self.Logger_server_Dashboard.print_and_log(f"[[34m+[0m] Connection Established with {ClientInfo}", message_type="info")
                self.handle_file_transfer(ClientConn, ClientInfo, application)
        except Exception as e:
            self.Logger_server_Dashboard.print_and_log(f"[[31m![0m] Error in Handling a server - ServerHandler: {e}", message_type="error")
        finally:
            # Remove the client from the shared registry so it does not leak and
            # cause false "duplicate user" rejections on reconnect.
            if negotiated_user_id is not None:
                self.unregister_client(user_id=negotiated_user_id)
            try:
                ClientConn.close()
            except OSError:
                pass

    def StartServer(self):
        """Bind/listen (retrying on EADDRINUSE) then accept clients in worker threads."""
        server = None
        try:
            # Resolve a bindable port first, retrying on "address already in use".
            while True:
                server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                try:
                    server.bind((self.ServerIP, self.ServerPort))
                    break
                except OSError as bind_error:
                    server.close()
                    if bind_error.errno == errno.EADDRINUSE:
                        self.Logger_server_Dashboard.print_and_log(f"[[31m![0m] Port {self.ServerPort} in use. Trying next available port.", message_type="warning")
                        self.ServerPort = self.check_for_port(self.ServerIP, self.ServerPort + 1, 8500)
                    else:
                        raise

            server.listen(5)
            self.Logger_server_Dashboard.print_and_log(f"[[35m*[0m] Listening on {self.ServerIP}:{self.ServerPort}", message_type="info")

            # Single accept loop; each client is handled in its own daemon thread
            # so a slow or hostile client cannot stall the others.
            while True:
                client_socket, addr = server.accept()
                client_socket.settimeout(30)
                self.Logger_server_Dashboard.print_and_log(f"[[34m+[0m] Accepted connection from {addr}", message_type="info")
                threading.Thread(target=self.ServerHandler, args=(client_socket, addr), daemon=True).start()

        except KeyboardInterrupt:
            self.Logger_server_Dashboard.print_and_log("[[35m*[0m] Server shutting down (KeyboardInterrupt).", message_type="info")
        except Exception as e:
            self.Logger_server_Dashboard.print_and_log(f"[[31m![0m] Error in Starting a Server - StartServer: {e}", message_type="error")
        finally:
            if server is not None:
                server.close()


def _build_arg_parser():
    parser = argparse.ArgumentParser(description="FileServer_Proxy server dashboard.")
    parser.add_argument("--host", default=None, help="IP to bind (default: auto-detected LAN IP).")
    parser.add_argument("--port", type=int, default=None, help="Port to listen on (default: first free port from 8000).")
    parser.add_argument("--receive-dir", default=None, help="Directory to store files sent by clients.")
    parser.add_argument("--serve-file", default=None, help="File to send to clients using the 'receiver' application.")
    parser.add_argument("--verbose", action="store_true", help="Enable verbose output.")
    return parser


def main(argv=None):
    args = _build_arg_parser().parse_args(argv)
    server_dashboard = Server_Dashboard(
        ServerIP=args.host,
        ServerPort=args.port,
        verbose=args.verbose,
        receive_dir=args.receive_dir,
        serve_file=args.serve_file,
    )
    server_dashboard.server_details()
    server_dashboard.StartServer()


if __name__ == "__main__":
    main()
