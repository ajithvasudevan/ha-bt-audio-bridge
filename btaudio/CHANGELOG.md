# Changelog

## 3.3.2

- `notify_ha` now logs a **warning with the HTTP status** when a push fails
  (e.g. a wrong/renamed `notify_service`) instead of silently swallowing it.

## 3.3.1

- Connect/disconnect notifications are now driven by a dedicated 3s poll of
  BlueZ's `Connected` flag (the old 8s sink-based check lagged PulseAudio and
  missed normal off/on cycles).

## 3.3.0

- App notifications: optional `notify_service` config option — pings that notify
  service (e.g. a mobile app) when the headset connects/disconnects.

(3.2.0 was an experimental AVRCP-hardware-button build; not supported on headless
BlueZ and not released.)

## 3.1.0

- First standalone-repository release.
- `ha_entity` is now a configuration option (was hardcoded); blank disables the
  HA rename / pause-resume integration.
- Active, rate-limited reconnect of the target headset (every ~20s) so it
  recovers on its own once the headset is free.
- Pause the player when the headset disconnects (no A2DP sink) and resume on
  reconnect, so HA never shows phantom "playing".
- Ingress **Scan & Pair** Web UI: audio-only scan, Trusted-based "known" state,
  honest 🟢/⚪ connection status with auto-refresh.
- Friendly name follows the headset's Bluetooth name via the entity-registry
  override (core WebSocket API).
- Default headset MAC removed; the Web UI / auto-detect manages it.

## 3.0.x (pre-repository, local add-on)

- Rebuilt around HAOS's system PulseAudio (`hassio_audio`) instead of a bundled
  PipeWire/BlueZ stack (which fought the system one for the adapter).
- squeezelite → ALSA(pulse) → A2DP sink; player exposed to MA via SlimProto.
