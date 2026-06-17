# Bluetooth Audio Bridge

Play a Music Assistant queue to a Bluetooth headset/speaker connected to the
HAOS host. Scan, pair and switch headsets from the add-on's own **Web UI** — no
terminal, no shell scripts.

## How it works

```
Music Assistant ──SlimProto──► squeezelite ──ALSA(pulse)──► hassio_audio PulseAudio ──A2DP──► BT headset
                                                                         ▲
                            Ingress "Scan & Pair" panel ── bluetoothctl ─┘ (host org.bluez)
```

HAOS's system PulseAudio (`hassio_audio`) already owns the Bluetooth A2DP stack
(`module-bluez5-discover`) and exposes a connected headset as
`bluez_sink.<MAC>.a2dp_sink`. The add-on runs **squeezelite** into that sink and
presents the player to Music Assistant. A small Ingress web server handles
scanning/pairing/switching via `bluetoothctl`.

## Using it

1. Open the panel: add-on page → **Open Web UI** (or the **BT Audio** sidebar item).
2. Put a new headset in pairing mode, click **Scan for Headsets** (audio devices only).
3. Click **Pair** (first time only), then **Use** to make it the active headset.

The header shows the current headset and **🟢 connected / ⚪ not connected**, and
auto-refreshes. Switching is one **Use** click — the add-on disconnects the old
headset, connects the new one, and re-points the audio. Only one headset plays
at a time (A2DP is 1:1).

## Configuration

| Option | Meaning |
| --- | --- |
| `headset_mac` | Usually blank — the Web UI manages it. Blank = auto-detect the connected A2DP headset. |
| `ha_entity` | The `media_player` entity to (a) rename after the headset's Bluetooth name and (b) auto-pause when the headset disconnects. Leave **blank** to disable that HA integration and just play audio. |
| `notify_service` | Notify service (no `notify.` prefix, e.g. `mobile_app_phone`) pinged when the headset connects/disconnects. Blank = no notifications. |

### Friendly name follows the headset
When `ha_entity` is set, the add-on sets that entity's **registry name override**
to the headset's Bluetooth name (e.g. "OpenRun Pro 2 by Shokz") via the core
WebSocket API. squeezelite's `-n` alone can't do this — Music Assistant fixes the
entity name at creation — so the override is what makes it follow the device, and
it re-applies whenever you switch headsets.

### Honest "playing" state
With no headset connected there's no A2DP sink, so audio would stream into
PulseAudio's null sink while HA still shows *playing*. When `ha_entity` is set the
add-on **pauses** the player in that case and **resumes** on reconnect.

## Music Assistant
MA → Settings → Providers → add **Squeezelite / SlimProto**. The player then
appears (named after the headset) — point your dashboards/automations at the
`ha_entity` you configured.

## Caveats / troubleshooting
- **Latency** ~150–300 ms — fine for music, not for lip-synced TV.
- **One headset at a time.** Powered on + in range to connect; in pairing mode
  only for the first pairing.
- **"It's on but won't connect" (`br-connection-page-timeout`):** the headset is
  almost certainly connected to **another device (your phone)**. Disconnect it
  there, or enable the headset's **multipoint** mode so it can stay on both. The
  add-on retries the connection every ~20s once the headset is free.
- Pairs that don't *bond* (some headsets report `Bonded: no`) show `Paired: no`
  when off — the panel uses **Trusted** as the "known" signal, so that's fine.
- Scanning briefly shares the radio — expect a short audio hiccup if music is
  playing during a scan.

## Requirements / privileges
Home Assistant **OS** only. Uses `audio` (PulseAudio), `host_dbus`
(bluetoothctl), `host_network` (SlimProto), `homeassistant_api` (entity rename /
pause), and `ingress` (the Web UI). amd64 as published.
