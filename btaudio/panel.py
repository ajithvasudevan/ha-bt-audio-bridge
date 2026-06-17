#!/usr/bin/env python3
"""Ingress Web UI for the Bluetooth Audio Bridge add-on.

Scan / pair / select a Bluetooth headset without touching a terminal. The chosen
MAC is written to /data/selected_mac; run.sh watches that file, (re)connects the
device, derives squeezelite's player name from its Bluetooth name, and points
PulseAudio at it. Served only through Home Assistant Ingress (X-Ingress-Path).
"""
import json
import os
import re
import subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = 8099
SEL_FILE = "/data/selected_mac"
OPTIONS = "/data/options.json"
MAC_RE = re.compile(r"^([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}$")


def bt(args, timeout=20):
    try:
        return subprocess.run(
            ["bluetoothctl", *args], capture_output=True, text=True, timeout=timeout
        )
    except Exception as e:  # noqa: BLE001 - surface as empty result
        return subprocess.CompletedProcess(args, 1, "", str(e))


def parse_devices(text):
    out = {}
    for line in text.splitlines():
        m = re.match(r"Device ([0-9A-Fa-f:]{17})\s+(.+)", line.strip())
        if m:
            out[m.group(1).upper()] = m.group(2).strip()
    return out


def dev_info(mac):
    """Per-device flags via `bluetoothctl info` — reliable, unlike the
    `devices Paired|Connected` filters, and robust to devices that pair without
    bonding (Shokz: Paired flips to 'no' when off, but Trusted stays 'yes')."""
    out = bt(["info", mac], timeout=6).stdout

    def flag(k):
        m = re.search(r"^\s*%s:\s*(yes|no)\b" % k, out, re.M)
        return bool(m) and m.group(1) == "yes"

    nm = re.search(r"^\s*Name:\s*(.+)$", out, re.M)
    ic = re.search(r"^\s*Icon:\s*(.+)$", out, re.M)
    return {
        "name": nm.group(1).strip() if nm else "",
        "icon": ic.group(1).strip() if ic else "",
        "trusted": flag("Trusted"),
        "paired": flag("Paired"),
        "connected": flag("Connected"),
    }


def dev_name(mac):
    return dev_info(mac)["name"] if mac else ""


def configured_mac():
    try:
        v = open(SEL_FILE).read().strip()
        if v:
            return v.upper()
    except OSError:
        pass
    try:
        return (json.load(open(OPTIONS)).get("headset_mac") or "").strip().upper()
    except (OSError, ValueError):
        return ""


def list_devices(scan=False):
    if scan:
        bt(["power", "on"], timeout=5)
        bt(["--timeout", "10", "scan", "on"], timeout=15)
    alld = parse_devices(bt(["devices"], timeout=10).stdout)
    cfg = configured_mac()
    out = []
    for mac, name in alld.items():
        if name.replace("-", ":").upper() == mac:
            continue  # unnamed noise — skip (a headset always advertises a name)
        info = dev_info(mac)
        known = info["trusted"] or info["paired"]  # "Use" works for known devices
        # Show audio devices (Icon: audio-*) + anything already known; hide the
        # BLE noise (fans, sensors) that has no audio Class of Device.
        if not known and not info["icon"].startswith("audio"):
            continue
        out.append({
            "mac": mac,
            "name": info["name"] or name,
            "known": known,
            "connected": info["connected"],
            "active": mac == cfg,
        })
    out.sort(key=lambda d: (not d["active"], not d["connected"], not d["known"], d["name"].lower()))
    return out


INDEX = """<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<base href="{base}">
<title>Bluetooth Audio Bridge</title>
<style>
:root{color-scheme:light dark}
body{font-family:system-ui,-apple-system,Roboto,sans-serif;margin:0;padding:16px;max-width:680px}
h1{font-size:1.25rem;display:flex;align-items:center;gap:.5rem}
.muted{opacity:.7;font-size:.85rem}
button{font:inherit;padding:.5rem .9rem;border-radius:10px;border:1px solid #8884;background:#3b82f6;color:#fff;cursor:pointer}
button.sec{background:transparent;color:inherit}
button:disabled{opacity:.5;cursor:default}
.bar{display:flex;gap:.5rem;align-items:center;margin:.75rem 0}
.row{display:flex;align-items:center;gap:.6rem;padding:.7rem .8rem;border:1px solid #8883;border-radius:12px;margin:.5rem 0}
.row .nm{font-weight:600}
.row .mac{font-family:ui-monospace,monospace;font-size:.78rem;opacity:.7}
.grow{flex:1;min-width:0}
.badge{font-size:.7rem;padding:.1rem .45rem;border-radius:999px;border:1px solid #8886}
.badge.ok{background:#16a34a22;border-color:#16a34a}
.badge.act{background:#3b82f622;border-color:#3b82f6}
.spin{display:inline-block;width:1rem;height:1rem;border:2px solid #8886;border-top-color:#3b82f6;border-radius:50%;animation:s .8s linear infinite}
@keyframes s{to{transform:rotate(360deg)}}
</style></head><body>
<h1>🎧 Bluetooth Audio Bridge</h1>
<div id="status" class="muted">Loading…</div>
<div class="bar">
  <button id="scan">Scan for Headsets</button>
  <span id="scanmsg" class="muted"></span>
</div>
<div id="list"></div>
<p class="muted">Tip: put a new headset in pairing mode (hold its power button) before scanning.
Switching is one click — only one headset can play at a time.</p>
<script>
const $=s=>document.querySelector(s);
async function api(path,body){
  const o={method:body?'POST':'GET',headers:{'Content-Type':'application/json'}};
  if(body)o.body=JSON.stringify(body);
  const r=await fetch(path,o); return r.json();
}
function row(d){
  const el=document.createElement('div');el.className='row';
  const badges=[];
  if(d.active)badges.push('<span class="badge act">selected</span>');
  if(d.connected)badges.push('<span class="badge ok">connected</span>');
  else if(d.known)badges.push('<span class="badge">ready</span>');
  el.innerHTML=`<div class="grow"><div class="nm">${esc(d.name)}</div>
    <div class="mac">${d.mac} ${badges.join(' ')}</div></div>`;
  const btns=document.createElement('div');btns.style.display='flex';btns.style.gap='.4rem';
  if(!d.known){const b=mk('Pair');b.onclick=()=>act(b,'api/pair',{mac:d.mac});btns.appendChild(b);}
  const u=mk(d.active?'Selected':'Use');u.className=d.active?'sec':'';u.disabled=d.active;
  u.onclick=()=>act(u,'api/select',{mac:d.mac});btns.appendChild(u);
  el.appendChild(btns);return el;
}
function mk(t){const b=document.createElement('button');b.textContent=t;return b;}
function esc(s){return (s||'').replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));}
let busy=false;
async function act(btn,path,body){
  busy=true;btn.disabled=true;btn.innerHTML='<span class="spin"></span>';
  const r=await api(path,body);
  if(r&&r.ok===false){alert('Failed: '+(r.error||r.log||'see add-on log'));}
  busy=false;await load();
}
function render(s){
  const a=(s.devices||[]).find(d=>d.active);
  const conn=a&&a.connected?'🟢 connected':'⚪ not connected';
  $('#status').innerHTML = s.configured_mac
    ? `Current headset: <b>${esc(s.configured_name||s.configured_mac)}</b> — ${conn}`
    : 'No headset selected — using whichever A2DP device is connected.';
  const list=$('#list');list.innerHTML='';
  if(!s.devices.length){list.innerHTML='<p class="muted">No devices yet — press Scan.</p>';return;}
  s.devices.forEach(d=>list.appendChild(row(d)));
}
async function load(){render(await api('api/state'));}
$('#scan').onclick=async()=>{
  busy=true;const b=$('#scan');b.disabled=true;$('#scanmsg').innerHTML='<span class="spin"></span> scanning ~10s…';
  render(await api('api/scan',{}));b.disabled=false;$('#scanmsg').textContent='';busy=false;
};
load();
setInterval(()=>{if(!busy)load();},7000);
</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def _guard(self):
        if "X-Ingress-Path" not in self.headers:
            self.send_error(403, "Ingress only")
            return False
        return True

    def _send_json(self, obj, code=200):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def _read_json(self):
        n = int(self.headers.get("Content-Length", 0) or 0)
        if not n:
            return {}
        try:
            return json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return {}

    def do_GET(self):
        if not self._guard():
            return
        path = self.path.split("?")[0]
        if path in ("/", "/index.html"):
            base = self.headers.get("X-Ingress-Path", "").rstrip("/") + "/"
            b = INDEX.replace("{base}", base).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)
        elif path == "/api/state":
            self._send_json({
                "configured_mac": configured_mac(),
                "configured_name": dev_name(configured_mac()),
                "devices": list_devices(scan=False),
            })
        else:
            self.send_error(404)

    def do_POST(self):
        if not self._guard():
            return
        path = self.path.split("?")[0]
        body = self._read_json()
        mac = (body.get("mac") or "").strip().upper()
        if path == "/api/scan":
            self._send_json({"devices": list_devices(scan=True)})
        elif path == "/api/pair":
            if not MAC_RE.match(mac):
                return self._send_json({"ok": False, "error": "bad mac"}, 400)
            bt(["power", "on"], timeout=5)
            log = bt(["pair", mac], timeout=35).stdout
            bt(["trust", mac], timeout=8)
            bt(["connect", mac], timeout=20)
            info = bt(["info", mac], timeout=8).stdout
            self._send_json({"ok": "Paired: yes" in info, "log": log[-400:]})
        elif path == "/api/select":
            if not MAC_RE.match(mac):
                return self._send_json({"ok": False, "error": "bad mac"}, 400)
            with open(SEL_FILE, "w") as f:
                f.write(mac)
            bt(["trust", mac], timeout=8)
            bt(["connect", mac], timeout=20)
            self._send_json({"ok": True})
        else:
            self.send_error(404)

    def log_message(self, *a):  # quiet
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
