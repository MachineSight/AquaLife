echo "--- Stopping all sessions ---"

tmux kill-session -t sensor_bridge 2>/dev/null
tmux kill-session -t vision 2>/dev/null
tmux kill-session -t cloudflare 2>/dev/null
tmux kill-session -t telemetry 2>/dev/null

echo "--- All sessions stopped ---"
