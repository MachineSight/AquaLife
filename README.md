# AquaLife

AquaLife is a Raspberry Pi based fish monitoring and telemetry project built around three running sub-programs:

- `vision.py` for fish detection, tracking, and local analytics.
- `sensor_bridge.py` for reading ESP32 sensor data over serial and uploading it to Supabase.
- `RPi_telemetry.py` for sending Raspberry Pi system health data to Supabase.

The project is designed to run on a Raspberry Pi with a camera attached and an ESP32 connected to water-quality sensors. It also exposes a Flask web stream on port `5000`, which can be made available remotely through a Cloudflare tunnel.

## What It Does

- Tracks fish from a video stream or a live camera.
- Logs fish movement analytics to `fish_analytics.csv` and pushes it to supabase.
- Reads sensor data from an ESP32 and pushes it to Supabase.
- Monitors Raspberry Pi CPU temperature and uptime and pushes that telemetry to Supabase.
- Serves a web video stream on `http://localhost:5000`.
- Can be exposed to the internet using Cloudflare Tunnel.

## Project Layout

- `vision.py` - main computer vision app, Flask web stream, tracking, and analytics.
- `sensor_bridge.py` - serial bridge between ESP32 sensor readings and Supabase.
- `RPi_telemetry.py` - Raspberry Pi hardware telemetry uploader.
- `start_aqualife.sh` - tmux launcher script for the services.
- `stop_aqualife.sh` - tmux shutdown script.
- `requirements.txt` - Python dependencies.
- `config/custom_tracker.yaml` - Ultralytics ByteTrack configuration.
- `models/` - bundled model files for inference.
- `data/` - local input video media for testing.

## Raspberry Pi and Camera Setup

This project is intended to run on a Raspberry Pi with a camera attached.

In `vision.py`, the source is configured in the Flask route here:

```python
return Response(generate_frames(model_path="models/yolo8n.onnx", source="./data/test_video.mp4"), mimetype='multipart/x-mixed-replace; boundary=frame')
```

To use a live camera attached to the Raspberry Pi, change the `source` argument to `0`.

Example:

```python
return Response(generate_frames(model_path="models/yolo8n.onnx", source=0), mimetype='multipart/x-mixed-replace; boundary=frame')
```

When `source=0`, OpenCV reads from the default camera device on the Pi.

## ESP32 and Sensor Integration

The Raspberry Pi is integrated with an ESP32 over serial in `sensor_bridge.py`.

The bridge expects newline-delimited JSON messages from the ESP32 and uploads these fields to Supabase:

- `ph`
- `turbidity`
- `temperature`
- `dissolved_oxygen`

The serial port and baud rate are defined at the top of `sensor_bridge.py`:

```python
SERIAL_PORT = '/dev/ttyUSB0'
BAUD_RATE = 115200
```

If your ESP32 appears on a different device path, update `SERIAL_PORT` accordingly.

## Raspberry Pi Telemetry

`RPi_telemetry.py` reports basic Raspberry Pi system health to Supabase.

It reads:

- CPU temperature from `/sys/class/thermal/thermal_zone0/temp`
- Uptime from `/proc/uptime`

It writes those values to the `system_telemetry` table.

## Vision Pipeline

`vision.py` is the main computer vision service.

It uses:

- Flask for the web server.
- OpenCV for image handling and drawing overlays.
- Ultralytics YOLO with tracking enabled.
- `config/custom_tracker.yaml` for ByteTrack settings.
- `models/yolo8n.onnx` as the default model file.

Behavior in the script:

- Fish are tracked with persistent IDs.
- Per-frame centroid movement is used to estimate displacement and speed.
- Every `LOG_INTERVAL_FRAMES` frames, the script pushes summary metrics to Supabase.
- Per-fish metrics are appended to `fish_analytics.csv`.

## Local Web Interface

`vision.py` runs a Flask app on port `5000`:

```python
app.run(host='0.0.0.0', port=5000, debug=False, threaded=True)
```

Once it is running, the video stream is available locally at:

```text
http://localhost:5000
```

The route `/` redirects to `/video_feed`.

## Hardware Prototype Image

![Hardware prototype setup](assets/hardware-prototype.png)

> Raspberry Pi, camera, ESP32, and water-quality sensors assembled in the final AquaLife system.

## Web Dashboard

![AquaLife web dashboard](assets/web-dashboard.png)

> Live AquaLife dashboard running on the Raspberry Pi and exposed through the local Flask stream.
> The dashboard includes analytics, and insights tab.

## Cloudflare Tunnel

Cloudflare Tunnel is used to make the local web interface accessible from anywhere.

### Install Cloudflare Tunnel

On Raspberry Pi OS or Debian-based systems, install `cloudflared` with one of the following approaches.

#### Option 1: Install from package manager if available

```bash
sudo apt update
sudo apt install -y cloudflared
```

#### Option 2: Install from Cloudflare’s official package

Download the correct package for your Pi architecture from Cloudflare, then install it with `dpkg`.

Example for ARM64:

```bash
sudo dpkg -i cloudflared-linux-arm64.deb
```

If you are on 32-bit Raspberry Pi OS, use the ARM package that matches your system architecture.

### Start the tunnel

After the web server is running on port `5000`, expose it with:

```bash
cloudflared tunnel --url http://localhost:5000
```

That gives you a public URL that routes traffic back to the Flask app on the Pi.

## Installation

### 1. Clone or open the project

Move into the project directory on your Raspberry Pi.

### 2. Create and activate a virtual environment

```bash
python3 -m venv .aqualife-venv
source .aqualife-venv/bin/activate
```

### 3. Install Python dependencies

```bash
pip install -r requirements.txt
```

### 4. Create your `.env` file

This project expects the following environment variables:

```bash
SUPABASE_URL=
SUPABASE_KEY=
```

The `.gitignore` already excludes `.env` so secrets stay local.

### 5. Confirm hardware and model paths

- Make sure the ESP32 is connected and visible as the configured serial device.
- Make sure the camera is available if you use `source=0`.
- Make sure the model path in `vision.py` points to a valid file in `models/`.

## Running the Services

You can run the Python services directly:

```bash
python3 sensor_bridge.py
python3 vision.py
python3 RPi_telemetry.py
```

Because `vision.py` serves the web UI on port `5000`, start it before launching the Cloudflare tunnel.

### Using the launcher script

`start_aqualife.sh` starts all services in `tmux`, and `stop_aqualife.sh` stops them.

## Config Files

### `config/custom_tracker.yaml`

This file configures Ultralytics ByteTrack tracking behavior, including thresholds and track buffering.

## Notes

- `vision.py` currently points to `./data/test_video.mp4` as the default source. For a Raspberry Pi camera, change that source to `0`.
- The project is set up to upload data to Supabase, so you need valid Supabase credentials before the telemetry and sensor bridge scripts can work.
- The bundled model files in `models/` allow you to choose between ONNX and TFLite variants depending on deployment target.

## Contributors and Acknowledgements

[Abdulsalam Nafisat](https://www.linkedin.com/in/nafisat-abdulsalam-72b530252/), [Joel Abundant](https://www.linkedin.com/in/abundant-joel-5a8a79277/), [Adebayo Ilerioluwase](https://www.linkedin.com/in/ilerioluwase-adebayo/), [Emmanuel Pam](https://www.linkedin.com/in/emmanuel-john-2a9344298/)

Special thanks to [Dr. Taliha Folorunso](https://www.linkedin.com/in/eltalhah/) for ideation, support, and guidance.

## License

This project is distributed under the [Apache License 2.0](LICENSE).