"""Start the temporary local viewer for weighted-similarity query results."""

from __future__ import annotations

import argparse
import ipaddress
import os
import secrets
import sys
from pathlib import Path

import uvicorn


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the CBVR visual evaluation viewer")
    parser.add_argument("--host", default="127.0.0.1", help="A specific local IPv4 address, e.g. the Radmin VPN IP")
    parser.add_argument("--port", type=int, default=8001)
    args = parser.parse_args()
    address = ipaddress.ip_address(args.host)
    if address.version != 4 or address.is_unspecified or address.is_multicast or address.is_reserved:
        parser.error("--host must be a specific local IPv4 address, not 0.0.0.0")
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")

    from cbvr.api.visual_demo import create_app

    shared = not address.is_loopback
    password = None
    if shared:
        password = os.environ.get("CBVR_DEMO_PASSWORD") or secrets.token_urlsafe(18)
        if len(password) < 12:
            parser.error("CBVR_DEMO_PASSWORD must have at least 12 characters")
        print(f"Share URL: http://{address}:{args.port}", flush=True)
        print("Username: viewer", flush=True)
        if "CBVR_DEMO_PASSWORD" not in os.environ:
            print(f"Session password: {password}", flush=True)
    uvicorn.run(create_app(password=password), host=str(address), port=args.port)
