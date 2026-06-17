ARG BUILD_FROM
FROM $BUILD_FROM

ENV DEBIAN_FRONTEND=noninteractive

# squeezelite        = the network player Music Assistant targets (SlimProto)
# libasound2-plugins = ALSA 'pulse' pcm so squeezelite -o default reaches PulseAudio
# pulseaudio-utils   = pactl (pick + hold the headset as default sink)
# bluez              = bluetoothctl (scan / pair / connect) for the Web UI + run.sh
# python3            = the Ingress Scan & Pair web server (stdlib only)
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      squeezelite \
      libasound2-plugins \
      pulseaudio-utils \
      bluez \
      python3 \
      python3-websocket \
 && rm -rf /var/lib/apt/lists/*

COPY run.sh panel.py setname.py /
RUN chmod a+x /run.sh /panel.py /setname.py

CMD ["/run.sh"]
