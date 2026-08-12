import random
import time
from datetime import datetime, timezone

AGENTS = ["AGT-001", "AGT-002", "AGT-003", "AGT-004", "AGT-005"]

def generate_payload():
    """Generates a single telemetry payload with potential anomalies."""
    agent_id = random.choice(AGENTS)
    call_timestamp = datetime.now(timezone.utc).isoformat()
    noise_reduction_active = random.choice([True, False])
    
    # 10% chance of latency spike
    if random.random() < 0.10:
        audio_latency_ms = round(random.uniform(350, 600), 2)
    else:
        audio_latency_ms = round(random.uniform(100, 200), 2)
        
    sentiment_score = round(random.uniform(-1.0, 1.0), 2)
    
    payload = {
        "agent_id": agent_id,
        "call_timestamp": call_timestamp,
        "audio_latency_ms": audio_latency_ms,
        "noise_reduction_active": noise_reduction_active,
        "sentiment_score": sentiment_score
    }
    
    # Inject malformed data (approx 5% chance)
    rand_val = random.random()
    if rand_val < 0.025:
        # Drop audio_latency_ms
        del payload["audio_latency_ms"]
    elif rand_val < 0.05:
        # String instead of float for sentiment
        payload["sentiment_score"] = "very angry"
        
    return payload

def generate_batch(size=50):
    """Generates a batch of payloads, including occasional duplicates."""
    batch = []
    for _ in range(size):
        payload = generate_payload()
        batch.append(payload)
        
        # 5% chance to duplicate the exact payload to test deduplication
        if random.random() < 0.05:
            batch.append(payload.copy())
            
    return batch

if __name__ == "__main__":
    import json
    # For testing the generator independently
    print(json.dumps(generate_batch(5), indent=2))
