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

def get_processor_heat():
    """Reads the Raspberry Pi's internal CPU temperature."""
    try:
        with open("/sys/class/thermal/thermal_zone0/temp", "r") as f:
            return float(f.read()) / 1000.0
    except Exception:
        return 0.0

def get_operating_time():
    """Reads how many seconds the Pi has been running since last boot."""
    try:
        with open("/proc/uptime", "r") as f:
            return float(f.readline().split()[0])
    except Exception:
        return 0

print("Starting AquaLife Hardware Telemetry Monitor...")

while True:
    try:
        current_temp = get_processor_heat()
        current_uptime = int(get_operating_time())

        supabase.table("system_telemetry").insert({
            "core_temp": current_temp,
            "uptime_seconds": current_uptime
        }).execute()

        print(f"[Health Check] Heat: {current_temp:.1f}°C | Uptime: {current_uptime}s")
        
    except Exception as e:
        print(f"[Error] Failed to push telemetry: {e}")
    
    # Wait 10 seconds before checking again
    time.sleep(10)

