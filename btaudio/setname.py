#!/usr/bin/env python3
"""Set a Home Assistant entity's friendly-name override via the core WebSocket API.

Music Assistant fixes the media_player entity name at creation and won't change it
when squeezelite reconnects with a new -n. So to make the headset's Bluetooth name
the entity's friendly name, we set the registry *name override* (what the UI's
"rename entity" does) — it wins over whatever MA reports.

Usage: setname.py <entity_id> <name>
Needs 'homeassistant_api: true' (auth via SUPERVISOR_TOKEN through the proxy).
"""
import json
import os
import sys

try:
    import websocket  # python3-websocket
except ImportError:
    sys.exit("python3-websocket not installed")


def main():
    if len(sys.argv) < 3:
        sys.exit("usage: setname.py <entity_id> <name>")
    entity, name = sys.argv[1], sys.argv[2]
    token = os.environ.get("SUPERVISOR_TOKEN")
    if not token:
        sys.exit("no SUPERVISOR_TOKEN")

    ws = websocket.create_connection("ws://supervisor/core/websocket", timeout=10)
    try:
        json.loads(ws.recv())  # auth_required
        ws.send(json.dumps({"type": "auth", "access_token": token}))
        if json.loads(ws.recv()).get("type") != "auth_ok":
            sys.exit("auth failed")
        ws.send(json.dumps({
            "id": 1,
            "type": "config/entity_registry/update",
            "entity_id": entity,
            "name": name,
        }))
        resp = json.loads(ws.recv())
        if not resp.get("success"):
            sys.exit("update failed: " + json.dumps(resp.get("error", resp)))
        print("ok")
    finally:
        ws.close()


if __name__ == "__main__":
    main()
