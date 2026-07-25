#!/usr/bin/env python3
"""FileServer_Proxy -- unified CLI dashboard.

A single, branded entry point that drives the project's REAL capabilities:

  * a genuine end-to-end LOOPBACK self-test (server on an ephemeral port in a
    daemon thread, client handshake, real length-prefixed file transfer),
  * the command line to launch the real proxy / file server,
  * a reference for the custom 3-byte binary handshake protocol,
  * live system statistics via ``SysMonitor.Sensor``,
  * a log viewer for the project's rotating log files.

Modes (argparse)::

    python3 dashboard.py            # interactive menu loop
    python3 dashboard.py --demo     # scripted, non-interactive showcase (exits 0)
    python3 dashboard.py --help     # argparse help

The interactive loop is EOF/pipe-safe: piping ``/dev/null`` (or hitting Ctrl-D)
exits cleanly instead of spinning. Any server started here runs in a daemon
thread bound to an ephemeral port with socket timeouts, so nothing can block
process exit.
"""

import argparse
import io
import os
import socket
import sys
import threading
import time

# Make sibling project modules importable regardless of CWD.
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from proxy_client import General_User, APP_SENDER, APP_RECEIVER  # noqa: E402
from proxy_server import Server_Dashboard  # noqa: E402
from file_transfer import MAGIC, STATUS_OK, STATUS_FAIL  # noqa: E402

APP_NAME = "FileServer_Proxy"
TAGLINE = "A custom 3-byte-handshake TCP proxy & file-server framework"
LOG_DIR = os.path.join(PROJECT_ROOT, APP_NAME)

# ---------------------------------------------------------------------------
# Optional rich UI with a clean plain-ANSI fallback.
# ---------------------------------------------------------------------------
try:  # lazy guard -- the dashboard is fully functional without rich.
    from rich.console import Console
    from rich.panel import Panel
    from rich.table import Table
    from rich.text import Text
    from rich.prompt import Prompt
    _RICH = True
    _console = Console()
except Exception:  # pragma: no cover - exercised only when rich is absent
    _RICH = False
    _console = None


import re  # noqa: E402

# Matches rich style tags like [bold magenta], [/green], [dim] for the fallback
# path. Only lowercase style names + spaces + optional leading slash, so real
# content such as [OK], [*] or 0x2B|0x3B is left untouched.
_RICH_TAG = re.compile(r"\[/?[a-z][a-z ]*\]")


def _c(msg=""):
    """Print, routing through rich when available."""
    if _RICH:
        _console.print(msg)
    else:
        if isinstance(msg, str):
            msg = _RICH_TAG.sub("", msg)
        print(msg)


def ok(msg):
    _c(f"[green]✓ {msg}[/green]" if _RICH else f"[OK] {msg}")


def err(msg):
    _c(f"[red]✗ {msg}[/red]" if _RICH else f"[!!] {msg}")


def banner():
    if _RICH:
        title = Text(APP_NAME, style="bold cyan")
        sub = Text(TAGLINE, style="dim")
        _console.print(Panel(Text.assemble(title, "\n", sub),
                             border_style="cyan", padding=(1, 4)))
    else:
        line = "=" * 62
        print(f"\n{line}\n  {APP_NAME}\n  {TAGLINE}\n{line}")


def status_panel():
    logs = _log_files()
    rich_state = "available" if _RICH else "fallback (plain ANSI)"
    if _RICH:
        t = Table.grid(padding=(0, 2))
        t.add_column(style="dim", justify="right")
        t.add_column(style="bold")
        t.add_row("Python", sys.version.split()[0])
        t.add_row("Project root", PROJECT_ROOT)
        t.add_row("UI", rich_state)
        t.add_row("Transfer magic", MAGIC.decode())
        t.add_row("Log files", str(len(logs)))
        _console.print(Panel(t, title="Status", border_style="magenta"))
    else:
        print("\n-- Status --")
        print(f"  Python        : {sys.version.split()[0]}")
        print(f"  Project root  : {PROJECT_ROOT}")
        print(f"  UI            : {rich_state}")
        print(f"  Transfer magic: {MAGIC.decode()}")
        print(f"  Log files     : {len(logs)}")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _free_port():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def _wait_listening(port, timeout=5.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            probe = socket.create_connection(("127.0.0.1", port), timeout=0.5)
            probe.close()
            return True
        except OSError:
            time.sleep(0.05)
    return False


def _log_files():
    if not os.path.isdir(LOG_DIR):
        return []
    return sorted(
        os.path.join(LOG_DIR, f) for f in os.listdir(LOG_DIR)
        if f.endswith(".log")
    )


# ---------------------------------------------------------------------------
# Menu action (a): end-to-end loopback self-test
# ---------------------------------------------------------------------------
def run_loopback_selftest(quiet=True):
    """Start a real server, run the handshake, transfer a file, verify bytes.

    Returns a dict summarising the run. All I/O happens on an ephemeral
    loopback port inside a daemon thread with socket timeouts.
    """
    import tempfile

    old_timeout = socket.getdefaulttimeout()
    socket.setdefaulttimeout(15)
    tmpdir = tempfile.mkdtemp(prefix="fsp_selftest_")
    inbox = os.path.join(tmpdir, "inbox")
    payload = os.urandom(48 * 1024)
    src = os.path.join(tmpdir, "sample.bin")
    with open(src, "wb") as f:
        f.write(payload)

    result = {"handshake": False, "transferred": False, "verified": False,
              "bytes": len(payload), "port": None, "dest": None}

    # The server logs verbosely via print(); swallow that noise unless the
    # caller wants it. We redirect stdout only inside the MAIN thread for the
    # duration of the run -- the daemon server thread must NOT hold a
    # redirect_stdout context open (its accept-loop never returns, which would
    # leak the redirect for the rest of the process).
    port = _free_port()
    result["port"] = port
    srv = Server_Dashboard(ServerIP="127.0.0.1", ServerPort=port,
                           receive_dir=inbox)
    threading.Thread(target=srv.StartServer, daemon=True).start()

    sink = io.StringIO()
    saved_stdout = sys.stdout
    if quiet:
        sys.stdout = sink
    try:
        if not _wait_listening(port):
            raise RuntimeError("server did not start listening in time")

        client = General_User("127.0.0.1", port, user_id="selftest",
                              verbose=False)
        result["handshake"] = client.ConnToServer("selftest", APP_SENDER)
        if result["handshake"]:
            result["transferred"] = bool(client.send_file(src))

        # Wait for the server thread to finish writing.
        dest = os.path.join(inbox, "sample.bin")
        deadline = time.time() + 5
        while time.time() < deadline and not os.path.exists(dest):
            time.sleep(0.05)
        if os.path.exists(dest):
            with open(dest, "rb") as f:
                result["verified"] = (f.read() == payload)
            result["dest"] = dest
    finally:
        if quiet:
            sys.stdout = saved_stdout
        socket.setdefaulttimeout(old_timeout)
        # Clean up temp files.
        try:
            import shutil
            shutil.rmtree(tmpdir, ignore_errors=True)
        except Exception:
            pass
    return result


def action_selftest():
    _c("\n[cyan]Running end-to-end loopback self-test...[/cyan]")
    r = run_loopback_selftest(quiet=True)
    _c(f"  Ephemeral port : {r['port']}")
    (ok if r["handshake"] else err)(
        f"3-byte handshake {'completed' if r['handshake'] else 'failed'}")
    (ok if r["transferred"] else err)(
        f"File transfer {'acknowledged' if r['transferred'] else 'failed'} "
        f"({r['bytes']} bytes)")
    (ok if r["verified"] else err)(
        "Received bytes match source" if r["verified"]
        else "Byte verification FAILED")
    if r["handshake"] and r["transferred"] and r["verified"]:
        ok("SELF-TEST PASSED -- proxy, handshake and transfer all working")
    else:
        err("SELF-TEST FAILED")
    return r


# ---------------------------------------------------------------------------
# Menu action (b): how to start the real server
# ---------------------------------------------------------------------------
def action_start_command():
    py = os.path.basename(sys.executable) or "python3"
    _c("\n[cyan]Start the real proxy / file server with:[/cyan]\n")
    lines = [
        f"# Receive files from clients into ./received_files (default):",
        f"{py} proxy_server.py --host 0.0.0.0 --port 8000",
        "",
        f"# Serve one file to 'receiver' clients:",
        f"{py} proxy_server.py --port 8000 --serve-file ./Note.txt",
        "",
        f"# Connect a client and SEND a file:",
        f"{py} proxy_client.py --host <server-ip> --port 8000 "
        f"--mode send --file ./Note.txt",
        "",
        f"# Connect a client and RECEIVE a file:",
        f"{py} proxy_client.py --host <server-ip> --port 8000 "
        f"--mode receive --dest-dir ./downloads",
    ]
    if _RICH:
        _console.print(Panel("\n".join(lines), border_style="green",
                             title="commands"))
    else:
        for ln in lines:
            print("  " + ln)


# ---------------------------------------------------------------------------
# Menu action (c): protocol reference
# ---------------------------------------------------------------------------
HANDSHAKE_FRAMES = [
    ("C->S", "0xAA 0x2A 0x3C", "connect / client / request",
     "then user_id + 0x00"),
    ("S->C", "0x6C 0x0A 0x2A", "accepted / server / client", "request granted"),
    ("C->S", "0x3C 0x2A 0x2B|0x3B", "request / client / app",
     "0x2B=receiver, 0x3B=sender"),
    ("S->C", "0x6C 0x0A app", "accepted / server / app", "app granted"),
]

STATUS_CODES = [
    ("0xAA", "connect"), ("0xFF", "disconnect"),
    ("0x0A", "server"), ("0x2A", "client"),
    ("0x2B", "receiver (client receives)"), ("0x3B", "sender (client sends)"),
    ("0x3C", "request"), ("0x6C", "accepted"),
    ("0x0D", "Connection established"),
    ("0x09", "File transfer successful (FT ack)"),
    ("0x10", "File transfer failed (FT ack)"),
]


def action_protocol():
    _c("\n[cyan]3-byte handshake protocol[/cyan]")
    if _RICH:
        t = Table(show_header=True, header_style="bold magenta",
                  border_style="dim")
        t.add_column("Dir")
        t.add_column("3 bytes")
        t.add_column("Meaning")
        t.add_column("Notes", style="dim")
        for row in HANDSHAKE_FRAMES:
            t.add_row(*row)
        _console.print(t)
        st = Table(show_header=True, header_style="bold magenta",
                   border_style="dim", title="Selected status codes")
        st.add_column("Code", style="cyan")
        st.add_column("Meaning")
        for code, meaning in STATUS_CODES:
            st.add_row(code, meaning)
        _console.print(st)
    else:
        for d, b, m, n in HANDSHAKE_FRAMES:
            print(f"  {d}  {b:<20} {m:<28} {n}")
        print("\n  Status codes:")
        for code, meaning in STATUS_CODES:
            print(f"    {code}  {meaning}")
    _c(f"\n[dim]File stage magic={MAGIC.decode()}  "
       f"STATUS_OK=0x{STATUS_OK:02X}  STATUS_FAIL=0x{STATUS_FAIL:02X}[/dim]")


# ---------------------------------------------------------------------------
# Menu action (d): system stats
# ---------------------------------------------------------------------------
def action_sysstats(full=False):
    _c("\n[cyan]System statistics (via SysMonitor.Sensor)...[/cyan]")
    try:
        from SysMonitor import Sensor
    except Exception as e:  # pragma: no cover
        err(f"SysMonitor unavailable: {e}")
        return
    sensor = Sensor()
    # These print directly; run a fast, useful subset.
    checks = [sensor.OS_Info, sensor.Uptime, sensor.CPU_Checker,
              sensor.Memory_Checker, sensor.Disk_Checker, sensor.Network_Checker]
    if full:
        checks += [sensor.Battery_Checker, sensor.Logged_Users]
    for check in checks:
        try:
            check()
        except Exception as e:  # pragma: no cover
            err(f"{check.__name__}: {e}")


# ---------------------------------------------------------------------------
# Menu action (e): view logs
# ---------------------------------------------------------------------------
def action_logs(tail=12):
    _c("\n[cyan]Project log files[/cyan]")
    files = _log_files()
    if not files:
        _c("[yellow]  (no log files yet -- run the self-test first)[/yellow]")
        return
    for path in files:
        size = os.path.getsize(path)
        _c(f"\n[bold]{os.path.basename(path)}[/bold] [dim]({size} bytes)[/dim]")
        if size == 0:
            _c("[dim]  (empty)[/dim]")
            continue
        try:
            with open(path, "r", errors="replace") as f:
                lines = f.readlines()
            for ln in lines[-tail:]:
                print("  " + ln.rstrip())
        except Exception as e:  # pragma: no cover
            err(f"could not read {path}: {e}")


# ---------------------------------------------------------------------------
# Interactive menu
# ---------------------------------------------------------------------------
MENU = [
    ("Run end-to-end loopback self-test", action_selftest),
    ("Show command to start the real server", action_start_command),
    ("Show the 3-byte handshake protocol", action_protocol),
    ("Show live system statistics", action_sysstats),
    ("View project logs", action_logs),
]


def _print_menu():
    _c("")
    if _RICH:
        t = Table(show_header=False, box=None, padding=(0, 2))
        t.add_column(style="bold cyan", justify="right")
        t.add_column()
        for i, (label, _) in enumerate(MENU, 1):
            t.add_row(str(i), label)
        t.add_row("0", "[dim]Quit[/dim]")
        _console.print(Panel(t, title="Menu", border_style="cyan"))
    else:
        print("-- Menu --")
        for i, (label, _) in enumerate(MENU, 1):
            print(f"  {i}. {label}")
        print("  0. Quit")


def interactive_loop():
    banner()
    status_panel()
    while True:
        _print_menu()
        try:
            if _RICH:
                choice = Prompt.ask("[bold]Select[/bold]", default="0")
            else:
                choice = input("Select [0]: ").strip() or "0"
        except (EOFError, KeyboardInterrupt):
            # EOF / non-TTY / Ctrl-D / Ctrl-C -> clean exit, never loop.
            _c("\n[dim]No interactive input; exiting.[/dim]")
            return 0
        choice = choice.strip()
        if choice in ("0", "q", "quit", "exit"):
            _c("[dim]Goodbye.[/dim]")
            return 0
        if choice.isdigit() and 1 <= int(choice) <= len(MENU):
            try:
                MENU[int(choice) - 1][1]()
            except Exception as e:  # pragma: no cover
                err(f"action failed: {e}")
        else:
            err(f"invalid choice: {choice!r}")


# ---------------------------------------------------------------------------
# Demo mode
# ---------------------------------------------------------------------------
def run_demo(as_json=False):
    banner()
    status_panel()
    _c("\n[bold magenta]== DEMO: driving real features end-to-end ==[/bold magenta]")

    # 1) Protocol reference
    action_protocol()

    # 2) Real loopback self-test
    result = action_selftest()

    # 3) Start command
    action_start_command()

    # 4) A quick, fast slice of system stats
    action_sysstats(full=False)

    passed = result["handshake"] and result["transferred"] and result["verified"]
    _c("\n[bold magenta]== DEMO SUMMARY ==[/bold magenta]")
    (ok if passed else err)(
        f"loopback self-test: handshake={result['handshake']} "
        f"transfer={result['transferred']} verified={result['verified']}")

    if as_json:
        import json
        print("\n" + json.dumps({"selftest": result, "passed": passed}))

    return 0 if passed else 1


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
def build_parser():
    p = argparse.ArgumentParser(
        prog="dashboard.py",
        description=f"{APP_NAME} -- {TAGLINE}",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("--demo", action="store_true",
                   help="Run a scripted, non-interactive showcase and exit.")
    p.add_argument("--json", action="store_true",
                   help="With --demo, also print a machine-readable summary.")
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        if args.demo:
            return run_demo(as_json=args.json)
        # Non-TTY with no --demo: run the demo instead of a dead menu loop,
        # so piping (< /dev/null) still produces useful, bounded output.
        if not sys.stdin.isatty():
            return interactive_loop()
        return interactive_loop()
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
