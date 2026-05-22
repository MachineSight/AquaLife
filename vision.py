from flask import Flask, Response, redirect, url_for
import cv2
import math
import csv
import time
import os
from collections import deque
from ultralytics import YOLO
from dotenv import load_dotenv
from supabase import create_client, Client

# SUPABASE CONFIGURATION
# For security reasons, the supabase url and key has been set using environment variables.
# kindly create a .env file locally and store the appropriate variables 
# SUPABASE_URL and SUPABASE_KEY in it.

load_dotenv()
SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY")

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

app = Flask(__name__)

# --- ANALYTICS STORAGE ---
track_history = {}
distance_data = {}  
last_position = {}  
prev_data = {}      

LOG_INTERVAL_FRAMES = 60  # Push to Supabase/CSV every 2 seconds (at 30fps)

def initialize_model(model_path):
    return YOLO(model_path, task="detect")


def log_batch_analytics(data_list):
    with open("fish_analytics.csv", mode='a', newline='') as f:
        writer = csv.writer(f)
        writer.writerows(data_list)


def draw_tracking_ui(frame, box, track_id):
    x1, y1, x2, y2 = box
    cx, cy = int((x1 + x2) / 2), int((y1 + y2) / 2)


    if track_id not in track_history:
        track_history[track_id] = deque(maxlen=2)
    track_history[track_id].append((cx, cy))


    if track_id not in distance_data:
        distance_data[track_id] = 0.0
        last_position[track_id] = (cx, cy)
    
    px_prev_x, px_prev_y = last_position[track_id]
    px_displacement = math.sqrt((cx - px_prev_x)**2 + (cy - px_prev_y)**2)
    
    distance_data[track_id] += px_displacement
    last_position[track_id] = (cx, cy)


    # Bounding box
    cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
    cv2.putText(frame, f"ID: {track_id}", (x1, y1 - 10), 
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 2)
    
    points = list(track_history[track_id])
    for i in range(1, len(points)):
        cv2.line(frame, points[i-1], points[i], (255, 255, 255), 1)
    
    return frame, (cx, cy), px_displacement


def generate_frames(model_path, source):
    model = initialize_model(model_path)
    
    with open("fish_analytics.csv", mode='w', newline='') as f:
        writer_csv = csv.writer(f)
        writer_csv.writerow(["fish_id", "timestamp", "position", "distance_travelled", "speed"])

    frame_count = 0
    input_fps = 30.0 
    
    # Set source to 0 for live camera, or use video file path
    results = model.track(source=source, imgsz=320, conf=0.25, persist=True, tracker="./config/custom_tracker.yaml", stream=True)

    for result in results:
        frame = result.orig_img  
        h, w, _ = frame.shape
        frame_count += 1
        current_ts = round(frame_count / input_fps, 4)
        current_frame_data = []
        frame_speeds = []
        all_cx = []
        all_cy = []

        if result.boxes is not None and result.boxes.id is not None:
            boxes = result.boxes.xyxy.int().cpu().tolist()
            track_ids = result.boxes.id.int().cpu().tolist()
            fish_count = len(track_ids)

            for box, track_id in zip(boxes, track_ids):
                frame, current_pos, displacement = draw_tracking_ui(frame, box, track_id)
                frame_speeds.append(displacement)
                all_cx.append(current_pos[0])
                all_cy.append(current_pos[1])

                if frame_count % LOG_INTERVAL_FRAMES == 0:
                    total_px_dist = distance_data[track_id]
                    if track_id in prev_data:
                        last_ts, last_dist = prev_data[track_id]
                        speed_px_s = (total_px_dist - last_dist) / (current_ts - last_ts) if (current_ts - last_ts) > 0 else 0
                    else:
                        speed_px_s = total_px_dist / current_ts if current_ts > 0 else 0
                    
                    prev_data[track_id] = (current_ts, total_px_dist)
                    current_frame_data.append([track_id, current_ts, f"({current_pos[0]},{current_pos[1]})", round(total_px_dist, 2), round(speed_px_s, 2)])


            # PUSH BEHAVIORAL & SPATIAL DATA TO SUPABASE ---
            if frame_count % LOG_INTERVAL_FRAMES == 0:
                avg_speed_px_frame = sum(frame_speeds) / len(frame_speeds) if frame_speeds else 0
                
                # Convert pixels per frame to pixels per second for accurate dashboard metrics
                avg_speed_px_s = avg_speed_px_frame * input_fps
                
                # Calculate normalized centroid for the Heatmap (0-100)
                avg_cx = sum(all_cx) / len(all_cx) if all_cx else 0
                avg_cy = sum(all_cy) / len(all_cy) if all_cy else 0
                x_pos_norm = int((avg_cx / w) * 100)
                y_pos_norm = int((avg_cy / h) * 100)

                try:
                    # Explicitly cast to native Python types to prevent JSON encoding errors
                    payload = {
                        "avg_speed": float(round(avg_speed_px_s, 2)),
                        "fish_count": int(fish_count),
                        "x_pos": int(x_pos_norm),
                        "y_pos": int(y_pos_norm)
                    }
                    supabase.table("sensor_logs").insert(payload).execute()
                    print(f"[AI] Pushed: {payload['fish_count']} fish | Activity: {payload['avg_speed']} px/s | Pos: ({payload['x_pos']},{payload['y_pos']})")
                except Exception as e:
                    print(f"[AI] DB Error: {e}")


            if current_frame_data:
                current_frame_data.sort(key=lambda x: x[0])
                log_batch_analytics(current_frame_data)
        else:
            # If no fish detected, push 0 activity and null positions periodically
            if frame_count % LOG_INTERVAL_FRAMES == 0:
                try:
                    payload = {
                        "avg_speed": 0.0, 
                        "fish_count": 0,
                        "x_pos": None,
                        "y_pos": None
                    }
                    supabase.table("sensor_logs").insert(payload).execute()
                except Exception as e:
                    print(f"[AI] DB Error: {e}")


@app.route('/')
def index():
    return redirect(url_for('video_feed'))

@app.route('/video_feed')
def video_feed():
    return Response(generate_frames(model_path="models/yolo8n.onnx", source="./data/test_video.mp4"), mimetype='multipart/x-mixed-replace; boundary=frame')

if __name__ == "__main__":
    app.run(host='0.0.0.0', port=5000, debug=False, threaded=True)



