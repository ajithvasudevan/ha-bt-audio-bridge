# BT Audio Bridge — Home Assistant Add-on Repository

A Home Assistant OS add-on that plays **Music Assistant** (or any SlimProto
source) to a **Bluetooth headset/speaker** connected to the HA host — with a
built-in **Scan & Pair** Web UI so you never touch a terminal.

## Install

1. In Home Assistant: **Settings → Add-ons → Add-on Store → ⋮ (top-right) →
   Repositories**.
2. Paste this repository's URL and click **Add**:
   ```
   https://github.com/ajithvasudevan/ha-bt-audio-bridge
   ```
3. Find **Bluetooth Audio Bridge** in the store, click it, and **Install**.
4. Open the add-on's **Configuration**/Web UI and follow
   [the add-on docs](btaudio/DOCS.md).

> Requires **Home Assistant OS** (it uses the built-in `hassio_audio`
> PulseAudio and host BlueZ). amd64 only as published; rebuild for other arches.

## What's inside

| Path | |
| --- | --- |
| `repository.yaml` | Add-on repository metadata |
| `btaudio/` | The **Bluetooth Audio Bridge** add-on |

See [`btaudio/DOCS.md`](btaudio/DOCS.md) for how it works, configuration, and
caveats, and [`btaudio/CHANGELOG.md`](btaudio/CHANGELOG.md) for version history.

## License

MIT — do what you like, no warranty.
