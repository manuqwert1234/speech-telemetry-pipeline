# Enterprise Speech Telemetry Pipeline

This project simulates a data engineering pipeline for enterprise speech telemetry. It generates messy network traffic payloads from edge devices, validates them via an ETL script, stores valid data in a Supabase data warehouse, and visualizes the results on a real-time dashboard.

## Architecture

![Architecture](https://via.placeholder.com/800x400.png?text=Architecture+Diagram+-+Generator+->+ETL+->+Supabase+->+Dashboard)

1. **Data Generator (`data_generator.py`)**: Simulates network traffic, intentionally injecting anomalies like latency spikes, duplicate records, and malformed JSON (missing fields or wrong types).
2. **ETL Pipeline (`etl_pipeline.py`)**: Validates incoming data using Pydantic. It routes bad data to a Dead Letter Queue (DLQ) and upserts valid data into a Star Schema fact table to handle duplicates gracefully.
3. **Data Warehouse (Supabase/PostgreSQL)**: Stores data. A materialized view (`mv_agent_performance`) pre-calculates agent metrics.
4. **Dashboard (`frontend/`)**: A live-updating HTML/JS dashboard that connects directly to Supabase via WebSockets (`@supabase/supabase-js`) to render charts using Chart.js without HTTP polling.
5. **Orchestration (`.github/workflows/telemetry_pipeline.yml`)**: A GitHub Action cron job runs the ETL pipeline every 15 minutes.

## Setup Instructions

### 1. Database (Supabase)
- Create a new project on [Supabase](https://supabase.com).
- Run the SQL script located in `supabase_schema.sql` in the Supabase SQL Editor.
- This will create the `dim_agents`, `fact_telemetry`, and `dead_letter_queue` tables, and the `mv_agent_performance` view.

### 2. Python Environment
- Ensure Python 3.10+ is installed.
- Install dependencies: `pip install -r requirements.txt`
- Copy `.env.example` to `.env` and fill in your Supabase URL and Service Role Key.

### 3. Frontend Dashboard
- Open `frontend/app.js` and update `SUPABASE_URL` and `SUPABASE_ANON_KEY`.
- Serve the `frontend/` directory (e.g., using Vercel, Netlify, or just `python -m http.server 8000`).

## Edge Case Handling
- **Duplicates**: The `fact_telemetry` table has a composite unique constraint on `(agent_id, call_timestamp)`. The ETL script uses Supabase's `upsert` with `on_conflict="agent_id,call_timestamp"`, which updates the existing row rather than duplicating it.
- **Malformed Data**: Pydantic models strictly enforce schemas. If a payload drops a field or has the wrong type, it raises a `ValidationError`. The ETL script catches this and inserts the raw payload and error reason into the `dead_letter_queue` table.
