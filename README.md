# 📻 Libya Radio

A desk radio that streams live Libyan radio stations, with a 3D-printed map of Libya that lights up the city whose station is playing. You control it from your phone through a small web page, and it plays through a Bluetooth speaker.

![Changing stations from my phone](hardware/demo.gif)

▶️ [Full demo video with sound](hardware/demo.mp4)

## How it works

```
 Phone (web page) ──Wi-Fi──► Raspberry Pi 4 ──Bluetooth──► JBL speaker
                                 │
                                 └── GPIO ──► city LEDs on the Libya map
```

- The **Raspberry Pi 4** runs a small **Flask** web server (`radio_web.py`).
- Pick a station on the web page and the Pi streams it with **mpv**, using live streams found on [Radio Garden](https://radio.garden).
- Audio goes to a **Bluetooth speaker** through PipeWire.
- The station's city **lights up** on the map using PWM, and the other cities glow faintly.
- If a stream drops, the page says the station is offline and that city's LED blinks.

## Features

- 📱 Phone remote: play/stop, next/previous, volume, and stations grouped by city
- 🗺️ The playing city lights up and the rest of the map glows dim
- 🔊 Reconnects to the Bluetooth speaker by itself when you press play
- 🔁 Starts when the Pi boots, so you just plug it in

## Stations

| Station | City |
|---|---|
| Sahab 88.9 FM | Tripoli |
| Dar Al-Ifta 90.9 FM | Tripoli |
| Zuwara Quran 103.7 FM | Zuwara |
| Radio Nour Aleman 105.7 | Zliten |
| Taqwa Radio 89.5 FM | Bani Waled |
| LibyanaHITS 100.1 FM | Benghazi |
| Radio Al-Ummah 93.9 FM | Benghazi |

To add a station, find it on radio.garden, open it, and copy the last part of the link (`radio.garden/listen/name/`**`ID`**). Then add a line to `STATIONS` in `radio_web.py`:

```python
("Station name", "City", "ID"),
```

## Hardware

| Part | Notes |
|---|---|
| Raspberry Pi 4 (1 GB is enough) | Raspberry Pi OS Lite 64-bit |
| Bluetooth speaker | Any A2DP speaker (I used a JBL) |
| 5 × red LEDs | One per city |
| 5 × resistors | 220 Ω recommended (100 Ω works if only one LED is bright at a time) |
| Breadboard + jumper wires | No soldering needed |
| 3D-printed map, stand and base | Black PLA, STLs in `3d/` |

## Wiring

Each city: **Pi pin → resistor → LED long leg (+)**, and **LED short leg (–) → GND rail**.
Every pin used is on the Pi header's outside (even-numbered) row.

| City | GPIO | Physical pin | Wire |
|---|---|---|---|
| GND | — | 6 | ⚫ Black |
| Zuwara | 14 | 8 | 🟠 Orange |
| Tripoli | 15 | 10 | 🟤 Brown |
| Bani Waled | 18 | 12 | 🔵 Blue |
| Zliten | 23 | 16 | 🟡 Yellow |
| Benghazi | 24 | 18 | ⚪ White |
| Sabha *(planned)* | 25 | 22 | 🟢 Green |

> GPIO 14 and 15 are the serial pins. They work fine for LEDs as long as the serial console is off (the default). Zuwara may flicker briefly at boot.

![Wiring](hardware/wiring.png)

## Setup

### 1. Flash the Pi
Flash **Raspberry Pi OS Lite (64-bit)** with Raspberry Pi Imager. In the settings, set a hostname (I used `libyaradio`), a username, Wi-Fi and SSH. Then:

```bash
ssh <user>@libyaradio.local
```

If Wi-Fi won't connect, set the Wi-Fi country (use your own country code):
```bash
sudo raspi-config nonint do_wifi_country CA
```

### 2. Install packages
```bash
sudo apt update
sudo apt install -y python3-flask python3-gpiozero mpv \
  pipewire wireplumber libspa-0.2-bluetooth pulseaudio-utils
```

### 3. Bluetooth audio on a headless Pi
WirePlumber blocks Bluetooth audio when nobody is logged in at a screen. These steps fix that:

```bash
loginctl enable-linger $USER
sudo rfkill unblock bluetooth

mkdir -p ~/.config/wireplumber/wireplumber.conf.d
cat > ~/.config/wireplumber/wireplumber.conf.d/80-headless-bluetooth.conf <<'EOF'
monitor.bluez.seat-monitoring = disabled
EOF
systemctl --user restart wireplumber
```

Pair the speaker. Put it in pairing mode, then do it all in one `bluetoothctl` session:
```
bluetoothctl
power on
scan on
# wait until the speaker shows up, then:
pair XX:XX:XX:XX:XX:XX
trust XX:XX:XX:XX:XX:XX
connect XX:XX:XX:XX:XX:XX
exit
```

Check that it's the default output with `wpctl status`. If it isn't, run `wpctl set-default <id>`.

### 4. Get the code
Copy `radio_web.py` to your home folder, and set `SPEAKER` at the top to your speaker's address.

Test the LEDs first:
```bash
python3 city_test.py
```

Then run the radio:
```bash
python3 radio_web.py
```
Open **http://libyaradio.local:5000** on your phone (on the same Wi-Fi).

### 5. Start on boot
```bash
mkdir -p ~/.config/systemd/user
cp libyaradio.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now libyaradio
```

## 3D printing

All parts were printed in black PLA on a FlashForge Adventurer 5M, with no screws or soldering. The parts push-fit and hot-glue together. Each STL is already laid flat, the way it prints.

| File | Size (mm) | Notes |
|---|---|---|
| `3d/base.stl` | 216 × 140 × 45 | Holds the Pi and breadboard. Prints top-down, no supports |
| `3d/bottom_plate.stl` | 209 × 133 × 12 | Friction-fit pins into the base |
| `3d/stand.stl` | 170 × 158 × 19 | Holds the map upright |
| `3d/libya_map.stl` | 208 × 199 × 3 | The map, with a hole for each city's LED |

## Settings

At the top of `radio_web.py`:

| Setting | What it does |
|---|---|
| `SPEAKER` | Bluetooth address of your speaker |
| `BRIGHT` | Brightness of the playing city (0–1) |
| `DIM` | Glow of the other cities (0 = off) |
| `CITY_PINS` | Which GPIO each city's LED is on |
| `STATIONS` | Station name, city and Radio Garden ID |

## Repo layout

```
libya-radio/
├── README.md
├── radio_web.py          # web server, player and LEDs
├── city_test.py          # lights each city one by one
├── libyaradio.service    # systemd user service
├── requirements.txt
├── hardware/             # demo video and GIF, photo, wiring diagram
└── 3d/                   # STL files for the map, stand and base
```

## Future plans

- 🎛️ Rotary encoder to change stations and volume without a phone
- 🖥️ Small OLED screen showing the station name
- 🟢 Add Sabha to the map
- 🧩 Custom PCB HAT to replace the breadboard
- 🌍 **Version 2: a world globe** with addressable LEDs for stations everywhere

## Credits

Stations are found through [Radio Garden](https://radio.garden). All streams belong to their stations. This is a personal, non-commercial project.
