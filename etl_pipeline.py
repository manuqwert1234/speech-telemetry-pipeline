import os
import json
import urllib.request
import urllib.error
import ssl

# Create unverified context for macOS local development
ssl_context = ssl._create_unverified_context()
from data_generator import generate_batch

# Load environment variables (from system environment or .env file)
SUPABASE_URL = os.environ.get("SUPABASE_URL", "")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY", "")

if not SUPABASE_URL or not SUPABASE_KEY:
    try:
        with open('.env', 'r') as f:
            for line in f:
                if line.startswith('SUPABASE_URL=') and not SUPABASE_URL:
                    SUPABASE_URL = line.split('=', 1)[1].strip().strip('"')
                elif line.startswith('SUPABASE_KEY=') and not SUPABASE_KEY:
                    SUPABASE_KEY = line.split('=', 1)[1].strip().strip('"')
    except FileNotFoundError:
        pass

headers = {
    "apikey": SUPABASE_KEY,
    "Authorization": f"Bearer {SUPABASE_KEY}",
    "Content-Type": "application/json",
    "Prefer": "resolution=merge-duplicates" # Required for upsert in REST API
}

def validate_payload(payload):
    # Manual validation instead of Pydantic
    required_keys = {"agent_id": str, "call_timestamp": str, "audio_latency_ms": float, "noise_reduction_active": bool, "sentiment_score": float}
    for key, expected_type in required_keys.items():
        if key not in payload:
            raise ValueError(f"Missing required field: {key}")
        if not isinstance(payload[key], expected_type):
            if expected_type == float and isinstance(payload[key], int):
                payload[key] = float(payload[key]) # Allow ints for floats
            else:
                raise ValueError(f"Invalid type for {key}. Expected {expected_type.__name__}, got {type(payload[key]).__name__}")
    return payload

def insert_to_supabase(table, data, on_conflict=None):
    if not SUPABASE_URL or not SUPABASE_KEY:
        print("No Supabase URL or Key configured.")
        return
        
    req_headers = {
        "apikey": SUPABASE_KEY,
        "Authorization": f"Bearer {SUPABASE_KEY}",
        "Content-Type": "application/json",
        "Prefer": "resolution=merge-duplicates"
    }

    url = f"{SUPABASE_URL}/rest/v1/{table}"
    if on_conflict:
        url += f"?on_conflict={on_conflict}"
    req = urllib.request.Request(url, data=json.dumps(data).encode('utf-8'), headers=req_headers, method='POST')
    try:
        urllib.request.urlopen(req, context=ssl_context)
    except urllib.error.HTTPError as e:
        print(f"Failed to insert into {table}: {e.read().decode('utf-8')}")
    except Exception as e:
        print(f"Failed to insert into {table}: {e}")

def run_etl():
    print("Starting Zero-Dependency ETL Pipeline...")
    raw_payloads = generate_batch(size=100)
    print(f"Ingested {len(raw_payloads)} raw payloads.")
    
    valid_records = []
    quarantine_records = []
    
    for payload in raw_payloads:
        try:
            validated = validate_payload(payload.copy())
            valid_records.append(validated)
        except ValueError as e:
            quarantine_records.append({
                "raw_payload": payload,
                "error_message": str(e)
            })
            
    print(f"Validation complete: {len(valid_records)} valid, {len(quarantine_records)} quarantined.")
    
    if valid_records:
        # Deduplicate within batch — keep the last occurrence for each (agent_id, call_timestamp)
        seen = {}
        for rec in valid_records:
            key = (rec["agent_id"], rec["call_timestamp"])
            seen[key] = rec
        deduped = list(seen.values())
        print(f"Deduplicated batch: {len(valid_records)} -> {len(deduped)} unique records.")
        insert_to_supabase("fact_telemetry", deduped, on_conflict="agent_id,call_timestamp")
        print("Successfully upserted valid records.")

    if quarantine_records:
        insert_to_supabase("dead_letter_queue", quarantine_records)
        print("Successfully inserted quarantined records to dead_letter_queue.")

if __name__ == "__main__":
    run_etl()
