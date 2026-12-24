# ⚡ llama.cpp Monitor

A single-file, real-time monitoring dashboard for [llama.cpp](https://github.com/ggml-org/llama.cpp) server. Zero dependencies — just one HTML file.

![llama.cpp](https://img.shields.io/badge/llama.cpp-monitor-blue?style=flat-square)
![CI](https://github.com/abhiFSD/llama.cpp-Monitor-Dashboard/actions/workflows/ci.yml/badge.svg)
![Zero Deps](https://img.shields.io/badge/dependencies-0-brightgreen)
![Single File](https://img.shields.io/badge/single_file-20KB-orange)

> I wrote it to watch my own llama-server (Qwen on an RTX 5080, 4 parallel slots). It works with any model and hardware llama.cpp supports.

![The dashboard with four slots: one reading a prompt, one generating, two idle](docs/screenshot.png)

*Screenshot taken against the bundled `mock-server.py`, so the numbers are simulated.*

## Features

- **Real-time tok/s** — per-slot and aggregate generation speed
- **Slot monitoring** — see which slots are idle, reading a prompt (prefill), or generating
- **Router mode** — works when one llama-server serves several models
- **Live sparkline charts** — generation speed, active slots over time
- **Completed request log** — history of finished generations with timing
- **Server stats** — cumulative tokens, decode calls, prompt/generation time
- **Optional GPU/CPU/RAM monitoring** — via lightweight sidecar script
- **Auto-detects** model name and slot count from llama.cpp metrics
- **Responsive** — works on desktop and mobile
- **Dark theme** — GitHub-inspired dark UI

## Quick Start

### 1. Start llama.cpp with metrics enabled

```bash
llama-server \
  -m your-model.gguf \
  --host 0.0.0.0 \
  --port 8080 \
  --metrics \
  --slots
```

> **Required flags:** `--metrics` and `--slots` must be enabled for the dashboard to work.

### 2. Serve the dashboard

**Option A: Use llama.cpp's built-in static file serving**

Copy `monitor.html` to your llama.cpp directory and access it at:
```
http://localhost:8080/monitor.html
```

llama.cpp serves static files from its working directory automatically.

**Option B: Open directly in browser**

```bash
# If llama.cpp is on localhost:8080 (default)
open monitor.html

# If llama.cpp is on a different host/port, use URL params
open "monitor.html?server=http://192.168.1.100:8080"
```

**Option C: Use any static file server**

```bash
python3 -m http.server 3000
# Then open http://localhost:3000/monitor.html?server=http://localhost:8080
```

### 3. (Optional) Hardware monitoring sidecar

For GPU, CPU, RAM, and disk metrics, run the included `hw-metrics.py` sidecar:

```bash
pip install flask psutil gputil
python3 hw-metrics.py --port 8083
```

The sidecar listens on `127.0.0.1` by default. To read it from another machine, start it with `--host 0.0.0.0` on a network you trust; it has no authentication.

Then open the dashboard with the `hw` parameter:
```
http://localhost:8080/monitor.html?hw=http://localhost:8083
```

### Try it without a model

`mock-server.py` (standard library only) serves the dashboard with simulated slots, metrics and hardware numbers:

```bash
python3 mock-server.py
# open http://localhost:8089/monitor.html?hw=http://localhost:8089

python3 mock-server.py --router
# behaves like router mode: open http://localhost:8089/monitor.html?model=demo-model
```

## Router mode

When llama-server runs in router mode (several models behind one server), `/metrics` and `/slots` need to know which model you mean. Pass it as `model`:

```
monitor.html?server=http://localhost:8080&model=my-model-name
```

The name shows next to the title. If you leave it out, or the name is wrong, the dashboard says so and lists the models the server reports, each as a link.

## URL Parameters

| Parameter | Default | Description |
|-----------|---------|-------------|
| `server` | Same origin | llama.cpp server URL (e.g., `http://host:8080`) |
| `model` | *(none)* | Model name, needed in router mode |
| `hw` | *(none)* | Hardware metrics sidecar URL (e.g., `http://host:8083`) |
| `slots` | Auto-detect | Number of slots (auto-detected from `/slots` endpoint) |
| `poll` | `1000` | Polling interval in milliseconds |

### Examples

```
# Local server, default port
monitor.html

# Remote server
monitor.html?server=http://192.168.1.50:8080

# With hardware metrics
monitor.html?server=http://192.168.1.50:8080&hw=http://192.168.1.50:8083

# Router mode
monitor.html?server=http://192.168.1.50:8080&model=my-model-name

# Slower polling (every 2 seconds)
monitor.html?poll=2000
```

## Hardware Metrics Sidecar

The optional `hw-metrics.py` script provides system metrics via a simple HTTP endpoint.

### Setup

```bash
# Install dependencies
pip install flask psutil

# For NVIDIA GPU metrics (optional)
pip install gputil

# Run
python3 hw-metrics.py --port 8083
```

### API

**GET `/hw`** — Returns JSON:

```json
{
  "gpu": {
    "util": "45",
    "temp": "62",
    "power": "150.5",
    "power_limit": "250.0",
    "fan": "35",
    "clock_gpu": "1800",
    "clock_mem": "9501",
    "vram_used": "12288",
    "vram_total": "16384",
    "vram_free": "4096"
  },
  "cpu": {
    "percent": 25.3,
    "freq": "3500",
    "cores": "8",
    "threads": "16"
  },
  "ram": {
    "used": "12.4",
    "total": "32.0",
    "percent": 38.8
  },
  "disk": {
    "percent": 55.2
  }
}
```

### Without GPU

If no NVIDIA GPU is detected (or GPUtil isn't installed), the GPU section is automatically hidden. CPU, RAM, and disk metrics still work.

## Requirements

- **llama.cpp** server with `--metrics` and `--slots` flags
- A modern web browser
- *(Optional)* Python 3 with Flask + psutil for hardware metrics

## How It Works

The dashboard polls two llama.cpp endpoints:

- **`/metrics`** — Prometheus-format metrics (tok/s, token counts, timing)
- **`/slots`** — Real-time slot status (active/idle, context size, progress)

Everything runs client-side in the browser. No backend, no build step, no dependencies.

## Thanks

- [@pjsgsy](https://github.com/pjsgsy) for the router mode change (#1)
- [@ifpig](https://github.com/ifpig) for the prefill state (#4)
- [@higkoo](https://github.com/higkoo) for the sidecar fixes (#2, #3)

Issues and pull requests are welcome.

## License

MIT
