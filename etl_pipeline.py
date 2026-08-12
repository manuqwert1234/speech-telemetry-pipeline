import os
import json
import ssl
import urllib.request
import urllib.error
import certifi
from pydantic import BaseModel, ValidationError

# Configure secure SSL context with Certifi CA bundle
ssl_context = ssl.create_default_context(cafile=certifi.where())

# Local fallback data generator
try:
    from data_generator import generate_batch
except ImportError:
    generate_batch = None

# Load environment variables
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


class TelemetryPayload(BaseModel):
    """Pydantic model for strict schema validation of speech telemetry."""
    agent_id: str
    call_timestamp: str
    audio_latency_ms: float
    noise_reduction_active: bool
    sentiment_score: float


def fetch_telemetry_from_api(api_url="http://localhost:8085/api/telemetry"):
    """Ingests raw telemetry payloads via REST API endpoint."""
    print(f"Fetching raw telemetry payloads from REST API endpoint ({api_url})...")
    try:
        req = urllib.request.Request(api_url)
        with urllib.request.urlopen(req, context=ssl_context, timeout=5) as response:
            if response.status == 200:
                data = json.loads(response.read().decode('utf-8'))
                print(f"Successfully ingested {len(data)} raw payloads from REST API.")
                return data
    except Exception as e:
        print(f"REST API endpoint unavailable ({e}). Falling back to in-process generator...")
    
    if generate_batch:
        return generate_batch(size=100)
    return []


def insert_to_supabase(table, data, on_conflict=None):
    """Executes secure HTTPS POST requests to Supabase PostgREST API."""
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
    print("Starting Enterprise Speech Telemetry ETL Pipeline...")
    raw_payloads = fetch_telemetry_from_api()
    
    valid_records = []
    quarantine_records = []
    
    for payload in raw_payloads:
        try:
            # Pydantic Schema Validation
            validated = TelemetryPayload(**payload)
            valid_records.append(validated.model_dump())
        except ValidationError as e:
            # Route bad/malformed data to Dead Letter Queue (DLQ)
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
        print("Successfully upserted valid records to fact_telemetry.")

    if quarantine_records:
        insert_to_supabase("dead_letter_queue", quarantine_records)
        print("Successfully inserted quarantined records to dead_letter_queue.")


if __name__ == "__main__":
    run_etl()
