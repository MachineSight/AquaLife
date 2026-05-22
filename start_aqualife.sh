#!/bin/bash

echo "===================================="
echo "  Starting AquaLife Services...  "
echo "===================================="

# 1. Kill any old sessions so we don't get duplicates
tmux kill-session -t sensor_bridge 2>/dev/null
tmux kill-session -t vision 2>/dev/null
tmux kill-session -t cloudflare 2>/dev/null
tmux kill-session -t telemetry 2>/dev/null

# Start the ESP32 Bridge
echo "Starting monitoring sensors..."
tmux new-session -d -s sensor_bridge 'python3 sensor_bridge.py'

# Start the AI Inference & Flask Server
echo "Starting AI Vision Stream..."
tmux new-session -d -s vision 'python3 vision.py'

# Start the Cloudflare Tunnel (Port 5000)
echo "Starting Cloudflare Tunnel..."
tmux new-session -d -s cloudflare 'cloudflared tunnel --url http://localhost:5000'

# Start the Raspberry-Pi hardware monitor
echo "Starting hardware telemetry..."
tmux new-session -d -s telemetry 'python3 RPi_telemetry.py'

echo "--- All systems running in background! ---"
echo "Names: sensor_bridge, vision, cloudflare, telemetry"

