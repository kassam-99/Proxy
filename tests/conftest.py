import os
import sys

# Make the project root (parent of this tests/ dir) importable so the top-level
# modules (proxy_server, proxy_client, file_transfer, ...) can be imported.
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)
