import serial
import json
import os
import time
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

# HARDWARE CONFIGURATION
SERIAL_PORT = '/dev/ttyUSB0' 
BAUD_RATE = 115200
UPLOAD_INTERVAL = 10  # Seconds between database pushes

def connect_serial():
    """Attempts to connect to the ESP32, retrying if it fails."""
    while True:
        try:
            ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=1)
            print(f"Connected to ESP32 on {SERIAL_PORT}")
            return ser
        except Exception as e:
            print(f"Waiting for ESP32... Error: {e}")
            time.sleep(5)

# Connect for the first time
ser = connect_serial()
last_upload_time = time.time()

# MAIN LISTENING LOOP
while True:
    try:
        if ser.in_waiting > 0:
            line = ser.readline().decode('utf-8', errors='ignore').strip()
            
            if line.startswith('{') and line.endswith('}'):
                try:
                    data = json.loads(line)
                    
                    # Extract sensors data
                    ph_val = data.get("ph")
                    turb_val = data.get("turbidity")
                    temp_val = data.get("temperature")
                    do_val = data.get("dissolved_oxygen")
                    
                    # Only upload if the interval time has passed
                    current_time = time.time()
                    if current_time - last_upload_time >= UPLOAD_INTERVAL:
                        
                        print(f"Pushing >> pH: {ph_val} | Turb: {turb_val} | Temp: {temp_val}")
                        
                        # Push water chemistry to Supabase
                        supabase.table("sensor_logs").insert({
                            "ph": ph_val,
                            "turbidity": turb_val,
                            "temperature": temp_val,
                            "dissolved_oxygen": do_val
                        }).execute()
                        
                        print("Water Data Uploaded")
                        last_upload_time = current_time
                        
                except json.JSONDecodeError:
                    print("Skipped a malformed JSON line.")
                except Exception as upload_error:
                    print(f"Upload Error: {upload_error}")
                    
        time.sleep(0.05) 

    except serial.SerialException:
        print("\nSerial Connection Lost. Reconnecting...")
        ser.close()
        ser = connect_serial()

    except KeyboardInterrupt:
        print("\nStopping AquaLife Bridge.")
        ser.close()
        break

