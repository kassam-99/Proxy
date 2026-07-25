from ReportGenerator import Report_Generator
from ServerLogs import Logs
from ServerSettings import Server

import socket
import struct





class Server_Functions(Server):
    
    
    def __init__(self, ServerIP=None, ServerPort=None, maxHostgroup=10, verbose=False):
        super().__init__(ServerIP, ServerPort, maxHostgroup, verbose)
        self.Reporter = Report_Generator()
        self.Logger_server_Functions = Logs()
        self.Logger_server_Functions.LogEngine("FileServer_Proxy", "Server_Functions")





    def check_for_port(self, host='localhost', p1=8000, p2=65535):
        self.Logger_server_Functions.print_and_log(f"[\u001b[35m*\u001b[0m] Scanning ports on host {host} from {p1} to {p2}.", message_type="info")
        for port in range(p1, p2 + 1):
            try:
                with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                    sock.settimeout(1)
                    if sock.connect_ex((host, port)) != 0:  # Port is available
                        self.Logger_server_Functions.print_and_log(f"[\u001b[34m+\u001b[0m] Found available port: {port}", message_type="info")
                        return port
                    
            except Exception as e:
                self.Logger_server_Functions.print_and_log(f"[\u001b[31m!\u001b[0m] Error while checking port {port} on {host}: {e}", message_type="error")
    
        raise Exception(f"[\u001b[31m!\u001b[0m] Couldn't find open port on {host} in range {p1}-{p2}.")
    




    def find_key_by_value(self, dict, value):
        for key, val in dict.items():
            if val == value:
                return key
        return None




    def recv_exact(self, sock, n):
        """Read exactly ``n`` bytes from ``sock`` (handling TCP fragmentation).

        TCP does not guarantee that an ``n``-byte write on the peer arrives as a
        single ``n``-byte read, so a plain ``recv(n)`` can legitimately return a
        short frame. This loops until ``n`` bytes are read, returning fewer bytes
        only when the peer closes the connection (EOF) so existing length checks
        can still treat a truncated frame as a protocol error.
        """
        buf = bytearray()
        while len(buf) < n:
            chunk = sock.recv(n - len(buf))
            if not chunk:  # peer closed
                break
            buf.extend(chunk)
        return bytes(buf)




    def unregister_client(self, user_id=None, username=None):
        """Remove a client/admin entry from the shared registry (thread-safe).

        Matches by ``user_id`` (or ``username``) so a disconnecting connection is
        actually removed from ``self.ConnClient`` / ``self.ConnAdmin`` instead of
        leaking forever and causing false "duplicate user" rejections on
        reconnect.
        """
        if user_id is None and username is None:
            return
        with self._registry_lock:
            for registry in (self.ConnClient, self.ConnAdmin):
                for entry in list(registry):
                    if (user_id is not None and entry.get("User ID") == user_id) or \
                       (username is not None and entry.get("Username") == username):
                        registry.remove(entry)
                        self.Logger_server_Functions.print_and_log(
                            f"[[34m+[0m] User ID {entry.get('User ID')} removed from registry.",
                            message_type="info"
                        )





    def send_request(self, user_conn, user_data, message, username=None, user_id=None, user_type=None, message_type=None):
        
        try:
            
            user_conn.send(message)
            log_message = (
                f"[\u001b[35m*\u001b[0m] The message was sent successfully:"
                f"\n    - User IP: {user_data[0]}"
                f"\n    - User Port: {user_data[1]}"
                f"\n    - Message: {message}"
            )
                
            if username:
                log_message += f"\n    - Username: {username}"
            if user_id:
                log_message += f"\n    - User ID: {user_id}"
            if user_type:
                log_message += f"\n    - User Type: {user_type}"
            if message_type:
                log_message += f"\n    - Message Type: {message_type}"
                
            self.Logger_server_Functions.print_and_log(log_message, message_type="info")
            return True
        
        except Exception as e:
    
            error_message = (
                f"[\u001b[31m!\u001b[0m] The message failed to send:"
                f"\n    - User IP: {user_data[0]}"
                f"\n    - User Port: {user_data[1]}"
                f"\n    - Message: {message}"
            )
                
            if username:
                error_message += f"\n    - Username: {username}"
            if user_id:
                error_message += f"\n    - User ID: {user_id}"
            if user_type:
                error_message += f"\n    - User Type: {user_type}"
            if message_type:
                error_message += f"\n    - Message Type: {message_type}"
                
            error_message += f"\n    - Error: {e}"
            
            self.Logger_server_Functions.print_and_log(error_message, message_type="error")
            return False





    def disconnect_user(self, user_conn, user_data, username=None, user_id=None, user_type=None):
        """Disconnect a user safely, log the event, and update connection lists."""
        
        try:
            
            # Log the disconnection attempt
            log_message = (
                f"[\u001b[35m*\u001b[0m] Attempting to disconnect user:"
                f"\n    - User IP: {user_data[0]}"
                f"\n    - User Port: {user_data[1]}"
            )
            if username:
                log_message += f"\n    - Username: {username}"
            if user_id:
                log_message += f"\n    - User ID: {user_id}"
            if user_type:
                log_message += f"\n    - User Type: {user_type}"
                
            self.Logger_server_Functions.print_and_log(log_message, message_type="info")
    
            # Send a disconnect command to the user
            disconnect_message = struct.pack(
                "BBB",
                self.find_key_by_value(self.user_status_code, "disconnect"),
                self.find_key_by_value(self.user_status_code, "server"),
                0xFF  # Padding byte
            )
            
            if self.send_request(user_conn, user_data, disconnect_message, username, user_id, user_type, "Disconnect"):
                log_message = (
                    f"[\u001b[35m*\u001b[0m] Disconnect message sent to user:"
                    f"\n    - User IP: {user_data[0]}"
                    f"\n    - User Port: {user_data[1]}"
                )
                if username:
                    log_message += f"\n    - Username: {username}"
                if user_id:
                    log_message += f"\n    - User ID: {user_id}"
                if user_type:
                    log_message += f"\n    - User Type: {user_type}"
                self.Logger_server_Functions.print_and_log(log_message, message_type="info")    
            
            else:
                log_message = (
                    f"[\u001b[35m*\u001b[0m] [\u001b[31m!\u001b[0m] Failed to send disconnect message to user:"
                    f"\n    - User IP: {user_data[0]}"
                    f"\n    - User Port: {user_data[1]}"
                )
                if username:
                    log_message += f"\n    - Username: {username}"
                if user_id:
                    log_message += f"\n    - User ID: {user_id}"
                if user_type:
                    log_message += f"\n    - User Type: {user_type}"
                self.Logger_server_Functions.print_and_log(log_message, message_type="warning")   
    
            # Close the connection
            user_conn.close()
            log_message = (
                f"[\u001b[35m*\u001b[0m] User disconnected successfully:"
                f"\n    - User IP: {user_data[0]}"
                f"\n    - User Port: {user_data[1]}"
            )
            if username:
                log_message += f"\n    - Username: {username}"
            if user_id:
                log_message += f"\n    - User ID: {user_id}"
            if user_type:
                log_message += f"\n    - User Type: {user_type}"
            self.Logger_server_Functions.print_and_log(log_message, message_type="info")    
    
            # Remove from connection lists. Keyed by the identifiers actually
            # available (user_id / username); no longer gated on all three
            # fields being non-None, so registered clients are really removed.
            self.unregister_client(user_id=user_id, username=username)


        except Exception as e:
            error_message = (
                f"[\u001b[31m!\u001b[0m] Error disconnecting user:"
                f"\n    - User IP: {user_data[0]}"
                f"\n    - User Port: {user_data[1]}"
            )
            if username:
                error_message += f"\n    - Username: {username}"
            if user_id:
                error_message += f"\n    - User ID: {user_id}"
            if user_type:
                error_message += f"\n    - User Type: {user_type}"
            error_message += f"\n    - Error: {e}"
            
            self.Logger_server_Functions.print_and_log(error_message, message_type="error")
            
                                
                    
