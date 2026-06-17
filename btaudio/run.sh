#!/usr/bin/with-contenv bashio
# shellcheck shell=bash
set -e

PLAYER_ID="02:00:00:00:b7:01"                 # stable squeezelite player id (not the headset)
SEL_FILE="/data/selected_mac"                 # written by the Ingress panel
HA_ENTITY="$(bashio::config 'ha_entity')"     # entity whose name follows the headset ('' disables)
NOTIFY_SVC="$(bashio::config 'notify_service')" # notify.<svc> for connect/disconnect pings ('' disables)
export PULSE_SERVER="${PULSE_SERVER:-unix:/run/audio/pulse.sock}"

# ---------------------------------------------------------------------------
# Ingress Scan & Pair web UI
# ---------------------------------------------------------------------------
bashio::log.info "Starting Scan & Pair web UI (ingress :8099)..."
python3 /panel.py &
PANEL_PID=$!

# ALSA 'default' -> PulseAudio (Supervisor provides a read-only asound.conf for
# audio:true add-ons; only write our own if none exists).
if [[ ! -e /etc/asound.conf ]]; then
    printf 'pcm.!default { type pulse }\nctl.!default { type pulse }\n' > /etc/asound.conf 2>/dev/null || true
fi

# ---------------------------------------------------------------------------
# Wait for the system PulseAudio.
# ---------------------------------------------------------------------------
for i in $(seq 1 30); do
    pactl info >/dev/null 2>&1 && break
    bashio::log.notice "Waiting for system PulseAudio (${i}/30)..."
    sleep 2
done
pactl info >/dev/null 2>&1 || bashio::exit.nok "Cannot reach system PulseAudio — is 'audio: true' set and the add-on rebuilt?"

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
effective_mac() {
    if [[ -s "${SEL_FILE}" ]]; then
        head -1 "${SEL_FILE}" | tr -d '[:space:]'
    else
        bashio::config 'headset_mac'
    fi
}

dev_name() {  # MAC -> Bluetooth name (empty if unknown)
    [[ -z "$1" ]] && return 0
    bluetoothctl info "$1" 2>/dev/null | sed -n 's/^[[:space:]]*Name:[[:space:]]*//p' | head -1
}

connect_mac() {
    [[ -z "$1" ]] && return 0
    bluetoothctl power on        >/dev/null 2>&1 || true
    bluetoothctl trust   "$1"    >/dev/null 2>&1 || true
    timeout 12 bluetoothctl connect "$1" >/dev/null 2>&1 || true
}

is_connected() { [[ -n "$1" ]] && bluetoothctl info "$1" 2>/dev/null | grep -q "Connected: yes"; }

# Point PulseAudio's default sink at the headset (specific MAC if given, else any
# A2DP sink) and move any live squeezelite stream onto it.
select_sink() {
    local want target
    [[ -n "$1" ]] && want="bluez_sink.${1//:/_}.a2dp_sink"
    if [[ -n "${want}" ]] && pactl list sinks short 2>/dev/null | grep -q "${want}"; then
        target="${want}"
    else
        target="$(pactl list sinks short 2>/dev/null | awk '/bluez_sink.*a2dp/{print $2; exit}')"
    fi
    [[ -z "${target}" ]] && return 1
    pactl set-default-sink "${target}" >/dev/null 2>&1 || true
    pactl list sink-inputs short 2>/dev/null | awk '{print $1}' | while read -r si; do
        pactl move-sink-input "${si}" "${target}" >/dev/null 2>&1 || true
    done
}

SL_PID=""
start_squeezelite() {  # $1 = display name
    [[ -n "${SL_PID}" ]] && kill "${SL_PID}" 2>/dev/null || true
    bashio::log.info "squeezelite as '${1}' (id ${PLAYER_ID})..."
    squeezelite -o default -n "${1}" -m "${PLAYER_ID}" -C 5 &
    SL_PID=$!
}

# Reflect reality in HA: with no A2DP sink the audio streams into PulseAudio's
# null sink while HA still shows "playing", so pause it (and resume on
# reconnect). homeassistant_api gives us the core REST API. (Only when ha_entity
# is set.)
ha_api() {  # METHOD path [json-body]
    local d="${3:-}"
    curl -s -m 8 -X "$1" -H "Authorization: Bearer ${SUPERVISOR_TOKEN}" \
        ${d:+-H "Content-Type: application/json" -d "${d}"} "http://supervisor/core/api/$2"
}
player_state() {
    ha_api GET "states/${HA_ENTITY}" | python3 -c "import sys,json;print(json.load(sys.stdin).get('state',''))" 2>/dev/null
}
pause_player()  { ha_api POST "services/media_player/media_pause" "{\"entity_id\":\"${HA_ENTITY}\"}" >/dev/null; }
resume_player() { ha_api POST "services/media_player/media_play"  "{\"entity_id\":\"${HA_ENTITY}\"}" >/dev/null; }
notify_ha() {  # $1 = message — push to the configured notify service
    [[ -z "${NOTIFY_SVC}" ]] && return 0
    local code
    code="$(curl -s -m 8 -o /dev/null -w '%{http_code}' -X POST \
        -H "Authorization: Bearer ${SUPERVISOR_TOKEN}" -H "Content-Type: application/json" \
        -d "{\"title\":\"Bluetooth Audio\",\"message\":\"$1\"}" \
        "http://supervisor/core/api/services/notify/${NOTIFY_SVC}" 2>/dev/null || echo 000)"
    if [[ "${code}" == 2* ]]; then
        bashio::log.info "notify (${NOTIFY_SVC}): $1"
    else
        bashio::log.warning "notify FAILED (HTTP ${code}) to '${NOTIFY_SVC}' — check the notify_service name. msg: $1"
    fi
}

# Dedicated fast poller for connect/disconnect notifications: BlueZ's Connected
# flag every 3s. (The main loop's 8s sink poll is too slow + lags PulseAudio, so
# normal off/on cycles slip between samples.) Reads the effective MAC each pass
# so it follows panel changes; the device's cached Name survives disconnects.
notify_watcher() {
    bashio::log.info "Connect/disconnect notifications: ${NOTIFY_SVC:-disabled}"
    local prev="init" mac conn nm
    while true; do
        mac="$(effective_mac)"
        if [[ -n "${mac}" ]] && bluetoothctl info "${mac}" 2>/dev/null | grep -q "Connected: yes"; then
            conn=1
        else
            conn=0
        fi
        if [[ "${prev}" != "init" && "${conn}" != "${prev}" ]]; then
            nm="$(dev_name "${mac}")"; [[ -z "${nm}" ]] && nm="BT Headset"
            if [[ "${conn}" == "1" ]]; then notify_ha "${nm} connected"; else notify_ha "${nm} disconnected"; fi
        fi
        prev="${conn}"
        sleep 3
    done
}

# ---------------------------------------------------------------------------
# Supervision loop: react to panel selection, keep everything healthy.
# ---------------------------------------------------------------------------
last_mac="__init__"
cur_name="BT Headset"
we_paused=0
last_connect_ts=0
notify_watcher &
WATCHER_PID=$!
while true; do
    mac="$(effective_mac)"
    if [[ "${mac}" != "${last_mac}" ]]; then
        if [[ "${last_mac}" != "__init__" && -n "${last_mac}" ]]; then
            bluetoothctl disconnect "${last_mac}" >/dev/null 2>&1 || true
        fi
        connect_mac "${mac}"
        sleep 2
        cur_name="$(dev_name "${mac}")"; [[ -z "${cur_name}" ]] && cur_name="BT Headset"
        start_squeezelite "${cur_name}"
        bashio::log.info "Headset target: ${mac:-auto-detect} -> name '${cur_name}'."
        # Make the HA entity's friendly name follow the headset (registry override;
        # MA won't update the entity name itself). Retry — core may lag at boot.
        if [[ -n "${HA_ENTITY}" ]]; then
            for _ in 1 2 3; do
                if python3 /setname.py "${HA_ENTITY}" "${cur_name}" >/dev/null 2>&1; then
                    bashio::log.info "HA friendly name set to '${cur_name}'."
                    break
                fi
                sleep 3
            done
        fi
        last_mac="${mac}"
    fi

    # Keep the target headset connected — it won't reliably reconnect to the host
    # on its own. Rate-limited (every 20s) so a page-timeout (headset off, or
    # connected to your phone) doesn't block the loop every cycle.
    now="$(date +%s)"
    if [[ -n "${mac}" ]] && ! is_connected "${mac}" && (( now - last_connect_ts >= 20 )); then
        last_connect_ts="${now}"
        connect_mac "${mac}"
    fi

    if select_sink "${mac}"; then
        sink_ok=1
        if [[ -n "${HA_ENTITY}" && "${we_paused}" == "1" ]]; then
            resume_player; we_paused=0
            bashio::log.info "Headset reconnected — resumed playback."
        fi
    else
        sink_ok=0
        if [[ -n "${HA_ENTITY}" && "$(player_state)" == "playing" ]]; then
            pause_player; we_paused=1
            bashio::log.notice "Headset not connected — paused (audio had no output)."
        fi
    fi
    kill -0 "${SL_PID}"      2>/dev/null || start_squeezelite "${cur_name}"
    kill -0 "${PANEL_PID}"   2>/dev/null || { python3 /panel.py & PANEL_PID=$!; }
    kill -0 "${WATCHER_PID}" 2>/dev/null || { notify_watcher & WATCHER_PID=$!; }
    sleep 8
done
