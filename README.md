# FileServer_Proxy

> A custom 3-byte-handshake TCP proxy & file-server framework, with a branded CLI dashboard.

## The idea

FileServer_Proxy is a small TCP file-server framework built around a **custom
binary handshake**. Before any bytes of a file move, a client and server
negotiate identity and intent using fixed 3-byte control frames. Once the
handshake succeeds, a length-prefixed file-transfer stage streams the payload
and returns a single status byte.

```
   client (proxy_client.General_User)          server (proxy_server.Server_Dashboard)
                 │                                            │
                 │  0xAA 0x2A 0x3C  + user_id\0   ───────────▶   connect / client / request
                 │  0x6C 0x0A 0x2A                ◀───────────   accepted / server / client
                 │  0x3C 0x2A 0x3B                ───────────▶   request / client / sender
                 │  0x6C 0x0A 0x3B                ◀───────────   accepted / server / app
                 │                                            │
                 │  FT01 | name_len | name | size | payload ─▶   recv_file() -> ./received_files
                 │  0x09 (STATUS_OK)              ◀───────────   acknowledged
                 ▼                                            ▼
```

The project is deliberately layered so the transport pieces are unit-testable:
`file_transfer.py` operates on any connected socket, and the client and server
live in importable, snake_case modules (`proxy_client.py`, `proxy_server.py`)
that double as runnable command-line entry points.

## Architecture

The client (`General_User`) negotiates the 3-byte handshake with the server
(`Server_Dashboard`), then the shared `file_transfer` layer streams the
length-prefixed payload to the server's upstream store (`received_files/`, or a
file the server serves back to a "receiver" client). The dashboard, system
monitor, reporting and logging modules are supporting roles around that core
flow.

```mermaid
flowchart LR
    subgraph client ["Client - proxy_client.py"]
        GU["General_User<br/>ConnToServer / send_file / receive_file"]
    end

    subgraph server ["Proxy / File Server - proxy_server.py"]
        SD["Server_Dashboard<br/>StartServer accept loop"]
        UH["ServerHandler<br/>verify_connection / 3-byte handshake"]
        CFG["ServerFunctions + ServerSettings<br/>status codes / port scan"]
        SD --> UH --> CFG
    end

    FT["file_transfer.py<br/>FT01 length-prefixed transfer"]
    STORE[("Upstream file store<br/>received_files/ or --serve-file")]

    GU -- "1. handshake frames" --> SD
    SD -- "2. accepted frames" --> GU
    GU -- "3. FT01 payload + ack" --> FT
    FT --> STORE

    subgraph support ["Supporting roles"]
        DASH["dashboard.py<br/>menu / --demo loopback self-test"]
        SM["SysMonitor.py<br/>CPU / mem / disk / net"]
        RG["ReportGenerator.py<br/>CSV / JSON / XML / HTML / MD / PDF"]
        LOG["ServerLogs.py<br/>rotating .log files"]
    end

    DASH -. drives .-> GU
    DASH -. drives .-> SD
    server -. writes .-> LOG
    server -. builds .-> RG
    DASH -. reads .-> SM
```

## Screenshots

Drop real captures into `docs/screenshots/` and uncomment the lines below.

<!-- ![Dashboard](docs/screenshots/dashboard.png) -->
<!-- ![Demo self-test](docs/screenshots/demo.png) -->

## Features

- **Custom 3-byte handshake** with identity (server/client), application
  (sender/receiver) and status negotiation (`ServerHandler.verify_connection`
  / `General_User.ConnToServer`).
- **Length-prefixed file transfer** (`file_transfer.send_file` / `recv_file`)
  with a `FT01` magic, big-endian framing, path-traversal-safe filenames, and a
  success/fail acknowledgement byte.
- **Threaded server**: one accept loop, each client handled in its own daemon
  thread, with `SO_REUSEADDR` and automatic retry on a busy port.
- **System monitoring** via `SysMonitor.Sensor` (CPU, memory, disk, network,
  OS, uptime, battery, temperatures).
- **Unified CLI dashboard** (`dashboard.py`) with a `rich` UI (plain-ANSI
  fallback), an interactive menu, and a scripted `--demo` that runs the real
  loopback flow end-to-end.

## Quickstart

```bash
pip install -r requirements.txt

python3 dashboard.py          # interactive, branded menu
python3 dashboard.py --demo   # scripted, non-interactive end-to-end showcase
```

Representative slice of the real `--demo` output:

```
== DEMO: driving real features end-to-end ==

Running end-to-end loopback self-test...
  Ephemeral port : 41351
✓ 3-byte handshake completed
✓ File transfer acknowledged (49152 bytes)
✓ Received bytes match source
✓ SELF-TEST PASSED -- proxy, handshake and transfer all working

== DEMO SUMMARY ==
✓ loopback self-test: handshake=True transfer=True verified=True
```

The self-test starts a real server on an ephemeral loopback port in a daemon
thread, performs the handshake, transfers a 48 KB sample file, and byte-verifies
the received copy — all in a couple of seconds, cleaning up its temp files.

## Usage

### Dashboard

```bash
python3 dashboard.py           # menu: self-test, start command, protocol,
                               #       system stats, log viewer
python3 dashboard.py --demo    # non-interactive showcase, exits 0 on success
python3 dashboard.py --demo --json   # also prints a machine-readable summary
```

The interactive loop is EOF/pipe-safe: `python3 dashboard.py < /dev/null`
exits promptly instead of spinning.

### Running the real server / client

```bash
# Server: receive files from clients into ./received_files (default)
python3 proxy_server.py --host 0.0.0.0 --port 8000

# Server: serve one file to 'receiver' clients
python3 proxy_server.py --port 8000 --serve-file ./Note.txt

# Client: send a file to the server
python3 proxy_client.py --host <server-ip> --port 8000 --mode send --file ./Note.txt

# Client: receive a file from the server
python3 proxy_client.py --host <server-ip> --port 8000 --mode receive --dest-dir ./downloads
```

### Docker

The server ships with a `Dockerfile` and a `docker-compose.yml`. The container
runs `proxy_server.py` on port 8000 and stores uploaded files under `/data`
(mount a volume to persist them).

```bash
# Build and run with docker compose (files land in ./received on the host)
docker compose up --build

# Or build and run the image directly
docker build -t proxy-fileserver .
docker run --rm -p 8000:8000 -v "$PWD/received:/data" proxy-fileserver
```

To serve a file to "receiver" clients instead, override the command, e.g.
`docker run ... proxy-fileserver --host 0.0.0.0 --port 8000 --serve-file /data/payload.bin`.

### Library API

```python
from proxy_server import Server_Dashboard
from proxy_client import General_User, APP_SENDER

# Server (bind + accept loop; run in a daemon thread for tests)
srv = Server_Dashboard(ServerIP="127.0.0.1", ServerPort=8000, receive_dir="inbox")
# srv.StartServer()

# Client: handshake then send a file
client = General_User("127.0.0.1", 8000, user_id="u1")
if client.ConnToServer("u1", APP_SENDER):   # APP_SENDER = 0x3B
    client.send_file("Note.txt")
```

## Protocol

### Handshake (3-byte frames)

| Dir  | 3 bytes             | Meaning                     | Notes                        |
|------|---------------------|-----------------------------|------------------------------|
| C→S  | `0xAA 0x2A 0x3C`    | connect / client / request  | followed by `user_id` + `\0` |
| S→C  | `0x6C 0x0A 0x2A`    | accepted / server / client  | request granted              |
| C→S  | `0x3C 0x2A 0x2B\|0x3B` | request / client / app   | `0x2B`=receiver, `0x3B`=sender |
| S→C  | `0x6C 0x0A app`     | accepted / server / app     | application granted          |

### File-transfer framing (after handshake)

```
MAGIC     4 bytes   b"FT01"
name_len  2 bytes   !H  (unsigned short)
name      N bytes   UTF-8 base file name
size      8 bytes   !Q  (unsigned long long)
payload   size bytes
ack       1 byte    receiver -> sender
```

### Status codes (selected)

| Code   | Meaning                          |
|--------|----------------------------------|
| `0xAA` | connect                          |
| `0xFF` | disconnect                       |
| `0x0A` | server                           |
| `0x2A` | client                           |
| `0x2B` | receiver (client receives a file)|
| `0x3B` | sender (client sends a file)     |
| `0x3C` | request                          |
| `0x6C` | accepted                         |
| `0x0D` | Connection established           |
| `0x09` | File transfer successful (FT ack)|
| `0x10` | File transfer failed (FT ack)    |

## Testing

```bash
python3 -m pytest -q
```

Current status: **31 passing** (smoke imports, handshake, end-to-end transfer,
report generation, and the dashboard `--demo` / EOF-safety tests).

## Project layout

```
Proxy/
├── dashboard.py          # unified branded CLI (menu + --demo)
├── proxy_server.py       # Server_Dashboard: bind/accept, handshake, transfer
├── proxy_client.py       # General_User: handshake + send/receive helpers
├── file_transfer.py      # length-prefixed send_file / recv_file (FT01)
├── ServerHandler.py      # verify_connection: server-side handshake validation
├── ServerFunctions.py    # port scan, send/disconnect helpers, status codes
├── SysMonitor.py         # Sensor: CPU/mem/disk/network/OS system stats
├── ServerLogs.py         # file-based logging (FileServer_Proxy/*.log)
├── ReportGenerator.py    # multi-format report generation
├── Dockerfile            # container image (python:3.12-slim)
├── docker-compose.yml    # one-command server container
├── requirements.txt
├── docs/                 # screenshots & extra docs
└── tests/                # pytest suite
```

## Requirements / optional dependencies

- **Required:** `psutil` (system monitor).
- **Optional (features degrade gracefully if missing):**
  - `rich` — polished dashboard UI; a plain-ANSI fallback is used when absent.
  - `reportlab` — PDF report output in `ReportGenerator.py`.
  - `plyer` — desktop notifications in `SysMonitor.py`.

Everything runs on the Python standard library otherwise (Python 3.13 tested).
