#!/usr/bin/env python3
"""
Libya Radio - web control
Run:   python3 radio_web.py
Open:  http://libyaradio.local:5000  (on your phone or laptop, same Wi-Fi)
"""
import subprocess, threading, time, re
from flask import Flask, jsonify, request
from gpiozero import PWMLED

# ---------- Settings ----------
SPEAKER = "90:F2:60:AE:83:82"   # JBL Bluetooth address
BRIGHT = 0.8                    # brightness of the city that's playing
DIM = 0.01                      # very faint glow for every other city

CITY_PINS = {
    "Zuwara": 14,      # pin 8 (serial TX pin: may flicker at boot)
    "Tripoli": 15,     # pin 10 (serial RX pin)
    "Zliten": 23,      # pin 16
    "Bani Waled": 18,  # pin 12
    "Benghazi": 24,    # pin 18
    # "Sabha": 25,     # pin 22 - uncomment once Sabha is wired
}

# (station name, city, Radio Garden ID = last part of the radio.garden link)
STATIONS = [
    ("Sahab 88.9 FM",           "Tripoli",    "Vrij1gTB"),
    ("Dar Al-Ifta 90.9 FM",     "Tripoli",    "t1K4r1np"),
    ("Zuwara Quran 103.7 FM",   "Zuwara",     "67J9cOTG"),
    ("Radio Nour Aleman 105.7", "Zliten",     "X2lTM7iv"),
    ("Taqwa Radio 89.5 FM",     "Bani Waled", "wPupp14P"),
    ("LibyanaHITS 100.1 FM",    "Benghazi",   "hOQgzrEJ"),
    ("Radio Al-Ummah 93.9 FM",  "Benghazi",   "W037Zt0k"),
]

URL = "https://radio.garden/api/ara/content/listen/{}/channel.mp3"

# ---------- Hardware / player ----------
app = Flask(__name__)
leds = {city: PWMLED(pin) for city, pin in CITY_PINS.items()}
lock = threading.Lock()
for _led in leds.values():
    _led.value = DIM
state = {"index": None, "playing": False, "offline": False}
player = None


def run(cmd, timeout=10):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout
    except Exception:
        return ""


def show_city(city):
    for c, led in leds.items():
        led.value = BRIGHT if c == city else DIM


def all_off():
    for led in leds.values():
        led.off()


def all_dim():
    for led in leds.values():
        led.value = DIM


def ensure_speaker():
    if "Connected: yes" not in run(["bluetoothctl", "info", SPEAKER], 5):
        run(["bluetoothctl", "connect", SPEAKER], 15)
        time.sleep(2)


def stop_player():
    global player
    p, player = player, None
    if p and p.poll() is None:
        p.terminate()
        try:
            p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            p.kill()


def watch(p, i):
    """If the stream stops on its own, mark the station offline and blink its city."""
    p.wait()
    with lock:
        if player is p and state["playing"] and state["index"] == i:
            state.update(playing=False, offline=True)
            city = STATIONS[i][1]
            all_dim()
            if city in leds:
                leds[city].blink(0.2, 0.2, n=6, background=False)
                leds[city].value = DIM


def play(i):
    global player
    with lock:
        state["playing"] = False
        stop_player()
        ensure_speaker()
        name, city, sid = STATIONS[i]
        state.update(index=i, playing=True, offline=False)
        show_city(city)
        player = subprocess.Popen(["mpv", "--no-video", "--really-quiet", URL.format(sid)])
        p = player
    threading.Thread(target=watch, args=(p, i), daemon=True).start()


def stop():
    with lock:
        state["playing"] = False
        stop_player()
        all_dim()


def get_volume():
    m = re.search(r"Volume:\s*([\d.]+)", run(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"], 5))
    return round(float(m.group(1)) * 100) if m else None


def set_volume(level):
    level = max(0, min(100, int(level)))
    run(["wpctl", "set-volume", "-l", "1.0", "@DEFAULT_AUDIO_SINK@", f"{level}%"], 5)


# ---------- Web API ----------
@app.get("/api/state")
def api_state():
    return jsonify(
        stations=[{"name": n, "city": c} for n, c, _ in STATIONS],
        cities=list(CITY_PINS),
        index=state["index"],
        playing=state["playing"],
        offline=state["offline"],
        volume=get_volume(),
    )


@app.post("/api/play/<int:i>")
def api_play(i):
    if 0 <= i < len(STATIONS):
        play(i)
    return api_state()


@app.post("/api/next")
def api_next():
    i = state["index"]
    play(0 if i is None else (i + 1) % len(STATIONS))
    return api_state()


@app.post("/api/prev")
def api_prev():
    i = state["index"]
    play(0 if i is None else (i - 1) % len(STATIONS))
    return api_state()


@app.post("/api/stop")
def api_stop():
    stop()
    return api_state()


@app.post("/api/volume")
def api_volume():
    set_volume((request.get_json(silent=True) or {}).get("level", 50))
    return api_state()


@app.get("/")
def index():
    return PAGE


PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Libya Radio</title>
<style>
  :root { --bg:#111; --card:#1c1c1c; --line:#2c2c2c; --text:#f2f2f2; --muted:#9a9a9a; --accent:#e8b04a; --bad:#e2574c; }
  * { box-sizing:border-box; }
  body { margin:0; font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif; background:var(--bg); color:var(--text); }
  main { max-width:480px; margin:0 auto; padding:20px 16px 40px; }
  h1 { font-size:22px; font-weight:600; margin:4px 0 16px; letter-spacing:.5px; }
  h1 span { color:var(--accent); }
  .now { background:var(--card); border:1px solid var(--line); border-radius:16px; padding:18px; margin-bottom:18px; }
  .label { font-size:12px; color:var(--muted); text-transform:uppercase; letter-spacing:1px; }
  .station { font-size:20px; font-weight:600; margin:6px 0 2px; }
  .city { color:var(--accent); font-size:15px; }
  .status { font-size:13px; color:var(--muted); margin-top:6px; min-height:18px; }
  .status.bad { color:var(--bad); }
  .controls { display:flex; gap:10px; margin-top:16px; }
  .controls button { flex:1; }
  button { font:inherit; color:var(--text); background:#262626; border:1px solid var(--line); border-radius:12px; padding:12px; cursor:pointer; }
  button:active { transform:scale(.98); }
  .play { background:var(--accent); color:#1a1300; border-color:var(--accent); font-weight:600; }
  .vol { display:flex; align-items:center; gap:10px; margin-top:16px; }
  .vol input { flex:1; accent-color:var(--accent); }
  .vol span { width:40px; text-align:right; color:var(--muted); font-size:13px; }
  .group { margin-top:18px; }
  .group h2 { font-size:14px; font-weight:600; color:var(--muted); margin:0 0 8px; }
  .list { display:flex; flex-direction:column; gap:8px; }
  .list button { text-align:left; display:flex; justify-content:space-between; align-items:center; }
  .list button.active { border-color:var(--accent); box-shadow:0 0 0 1px var(--accent) inset; }
  .dot { width:9px; height:9px; border-radius:50%; background:#333; flex:none; }
  .active .dot { background:var(--accent); box-shadow:0 0 8px var(--accent); }
</style>
</head>
<body>
<main>
  <h1>Libya <span>Radio</span></h1>

  <section class="now">
    <div class="label">Now playing</div>
    <div class="station" id="station">Nothing yet</div>
    <div class="city" id="city">Pick a station below</div>
    <div class="status" id="status"></div>
    <div class="controls">
      <button onclick="post('/api/prev')">⏮</button>
      <button class="play" id="playBtn" onclick="togglePlay()">▶ Play</button>
      <button onclick="post('/api/next')">⏭</button>
    </div>
    <div class="vol">
      <span>🔈</span>
      <input type="range" id="vol" min="0" max="100" step="5">
      <span id="volText">–</span>
    </div>
  </section>

  <div id="groups"></div>
</main>

<script>
let S = null, dragging = false;

async function post(url, body) {
  const r = await fetch(url, { method: 'POST', headers: {'Content-Type': 'application/json'},
                               body: body ? JSON.stringify(body) : null });
  render(await r.json());
}

function togglePlay() {
  if (S && S.playing) post('/api/stop');
  else post('/api/play/' + (S && S.index !== null ? S.index : 0));
}

function render(s) {
  S = s;
  const cur = s.index !== null ? s.stations[s.index] : null;
  document.getElementById('station').textContent = cur ? cur.name : 'Nothing yet';
  document.getElementById('city').textContent = cur ? cur.city : 'Pick a station below';
  const st = document.getElementById('status');
  st.className = 'status' + (s.offline ? ' bad' : '');
  st.textContent = s.offline ? 'Station seems offline, try another one' : (s.playing ? 'On air' : (cur ? 'Stopped' : ''));
  document.getElementById('playBtn').textContent = s.playing ? '■ Stop' : '▶ Play';
  if (!dragging && s.volume !== null) {
    document.getElementById('vol').value = s.volume;
    document.getElementById('volText').textContent = s.volume + '%';
  }

  const groups = document.getElementById('groups');
  const cities = [...s.cities, ...s.stations.map(x => x.city).filter(c => !s.cities.includes(c))];
  groups.innerHTML = '';
  [...new Set(cities)].forEach(city => {
    const items = s.stations.map((x, i) => ({...x, i})).filter(x => x.city === city);
    if (!items.length) return;
    const g = document.createElement('div'); g.className = 'group';
    g.innerHTML = '<h2></h2><div class="list"></div>';
    g.querySelector('h2').textContent = city;
    items.forEach(x => {
      const b = document.createElement('button');
      b.className = (s.index === x.i && s.playing) ? 'active' : '';
      b.innerHTML = '<span></span><span class="dot"></span>';
      b.firstChild.textContent = x.name;
      b.onclick = () => post('/api/play/' + x.i);
      g.querySelector('.list').appendChild(b);
    });
    groups.appendChild(g);
  });
}

const vol = document.getElementById('vol');
vol.addEventListener('input', () => { dragging = true; document.getElementById('volText').textContent = vol.value + '%'; });
vol.addEventListener('change', () => { dragging = false; post('/api/volume', {level: +vol.value}); });

async function refresh() {
  try { render(await (await fetch('/api/state')).json()); } catch (e) {}
}
refresh();
setInterval(refresh, 3000);
</script>
</body>
</html>
"""

if __name__ == "__main__":
    try:
        app.run(host="0.0.0.0", port=5000, threaded=True)
    finally:
        stop()
        all_off()
