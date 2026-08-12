# Enterprise Speech Telemetry Pipeline

An end-to-end data engineering pipeline for ingesting, validating, storing, and visualizing live edge-device speech telemetry data.

## Architecture & Flow

```
[ Edge Telemetry Generator ] 
          │
          ▼  (HTTP GET /api/telemetry)
[ Telemetry REST API Server (`api_server.py`) ]
          │
          ▼
[ Python ETL Engine (`etl_pipeline.py`) ] ───(Validation Error)───► [ Dead Letter Queue (`dead_letter_queue`) ]
          │
          ▼ (Pydantic Schema Validation & Deduplication)
[ Supabase Data Warehouse (`fact_telemetry`) ]
          │
          ├─────────────────────────────────────────┐
          ▼                                         ▼
[ Realtime WebSockets ]                  [ Auto-Updating Performance View ]
          │                                         │
          └───────────────────┬─────────────────────┘
                              ▼
                [ Operational Dashboard (`frontend/`) ]
```

### Components

1. **Edge REST API Server (`api_server.py`)**: Exposes a REST API endpoint (`http://localhost:8085/api/telemetry`) simulating live edge telemetry network traffic with intentional anomalies (latency spikes, duplicates, malformed JSON).
2. **ETL Pipeline Engine (`etl_pipeline.py`)**:
   - Ingests payloads over HTTP REST API.
   - Enforces schema validation using **Pydantic** (`TelemetryPayload`).
   - Routes invalid payloads to a **Dead Letter Queue (DLQ)** with detailed validation error reasons.
   - Deduplicates records and executes `UPSERT` queries on composite constraint `(agent_id, call_timestamp)`.
   - Uses strict TLS certificate verification with `certifi`.
3. **Database Layer (Supabase / PostgreSQL Star Schema)**:
   - `dim_agents`: Dimension table storing static call-center agent metadata.
   - `fact_telemetry`: Fact table for validated time-series metrics.
   - `dead_letter_queue`: Quarantine table for failed JSON payloads.
   - `mv_agent_performance`: Auto-updating view aggregating Average Handle Time (AHT), p95 audio latency, and sentiment scores per agent.
4. **Operational Dashboard (`frontend/`)**: Single-page UI utilizing Chart.js and Supabase Realtime via WebSockets to push live latency updates and DLQ counts instantly without polling.
5. **Orchestration (`.github/workflows/telemetry_pipeline.yml`)**: Scheduled GitHub Actions workflow running every 15 minutes to spin up the API server and execute the ETL pipeline.

---

## Setup & Running

### 1. Environment Setup
```bash
pip install -r requirements.txt
cp .env.example .env  # Add SUPABASE_URL and SUPABASE_KEY
```

### 2. Database Schema
Execute `supabase_schema.sql` in your Supabase SQL Editor.

### 3. Run Pipeline & API Server
```bash
# Start the Edge REST API Server
python3 api_server.py &

# Execute the ETL Pipeline
python3 etl_pipeline.py
```

### 4. Launch Dashboard
```bash
cd frontend && python3 -m http.server 8000
# Open http://localhost:8000
```
