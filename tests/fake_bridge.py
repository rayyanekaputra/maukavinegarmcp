"""stands in for StudioMCP.exe: answers initialize, tools/list and tools/call over stdio."""

import json
import sys
import time

for line in sys.stdin:
    msg = json.loads(line)
    if "id" not in msg:
        continue
    m = msg["method"]
    if m == "initialize":
        result = {"protocolVersion": "2025-06-18", "capabilities": {}, "serverInfo": {"name": "Fake", "version": "0"}}
    elif m == "tools/list":
        result = {"tools": [{"name": "run_code"}, {"name": "broken"}]}
    elif m == "tools/call":
        time.sleep(0.05)
        if msg["params"]["name"] == "broken":
            print(json.dumps({"jsonrpc": "2.0", "id": msg["id"], "error": {"code": -1, "message": "nope"}}), flush=True)
            continue
        result = {"content": [{"type": "text", "text": "ok"}]}
    elif m == "subscriptions/listen":
        # like StudioMCP.exe: an optional method it doesn't support
        print(json.dumps({"jsonrpc": "2.0", "id": msg["id"], "error": {"code": -32601, "message": m}}), flush=True)
        continue
    else:
        result = {}
    print(json.dumps({"jsonrpc": "2.0", "id": msg["id"], "result": result}), flush=True)
