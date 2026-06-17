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
| `repository.yaml` | Add-on repository metadata (HA reads this) |
| `btaudio/config.yaml` | Add-on manifest: options, schema, permissions, ingress |
| `btaudio/build.yaml` | Base image (`ghcr.io/hassio-addons/debian-base`) |
| `btaudio/Dockerfile` | Image build (installs squeezelite, PulseAudio utils, bluez, python) |
| `btaudio/run.sh` | Entry point: PulseAudio routing, headset connect, displays player, notifications |
| `btaudio/panel.py` | Ingress Scan & Pair Web UI |
| `btaudio/setname.py` | Sets the HA entity's friendly name to the headset's |
| `btaudio/DOCS.md` | How it works, configuration, caveats |
| `btaudio/CHANGELOG.md` | Version history |

Everything needed to build is here — the Supervisor pulls the base image and apt
packages at build time; there are no vendored binaries.

## Building & installing

**Normal install (recommended):** add this repo's URL (above) and click Install.
The Supervisor builds the image from `btaudio/Dockerfile` + `btaudio/build.yaml`
automatically — nothing to build by hand.

**Local install / development (no GitHub):** copy the `btaudio/` folder into
`/addons/` on the HA host (via the Samba or SSH add-on), then:

```
ha addons reload            # or: ha store reload   (pick up the new local add-on)
```

It appears under **Settings → Add-ons** as a local add-on; click **Install** and
the Supervisor builds it. After editing files, `ha addons rebuild local_btaudio`;
after changing `config.yaml` (manifest), bump `version:` and `ha addons update`.

**Manual image build (just to test the build):**

```
docker build --build-arg BUILD_FROM=ghcr.io/hassio-addons/debian-base:9.3.0 \
  -t btaudio ./btaudio
```

(It won't run standalone — it needs HA's `audio`/`host_dbus`/`ingress` wiring.)

### Requirements
Home Assistant **OS**, **amd64** (as published — change `arch`/base for others).
Uses the built-in `hassio_audio` PulseAudio and host BlueZ. Enable the
**Squeezelite / SlimProto** provider in Music Assistant to see the player.

## License

[MIT](LICENSE) — do what you like, no warranty.
