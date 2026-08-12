-- Dimension Table
CREATE TABLE IF NOT EXISTS dim_agents (
    agent_id VARCHAR(50) PRIMARY KEY,
    name VARCHAR(100),
    region VARCHAR(50),
    baseline_latency_tier VARCHAR(20)
);

-- Insert dummy data for dimension table
INSERT INTO dim_agents (agent_id, name, region, baseline_latency_tier) VALUES
('AGT-001', 'Alice Smith', 'US-East', 'Premium'),
('AGT-002', 'Bob Jones', 'EU-West', 'Standard'),
('AGT-003', 'Charlie Brown', 'US-West', 'Premium'),
('AGT-004', 'Diana Prince', 'AP-South', 'Standard'),
('AGT-005', 'Evan Wright', 'US-East', 'Standard')
ON CONFLICT (agent_id) DO NOTHING;

-- Fact Table
CREATE TABLE IF NOT EXISTS fact_telemetry (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    agent_id VARCHAR(50) REFERENCES dim_agents(agent_id),
    call_timestamp TIMESTAMPTZ,
    audio_latency_ms NUMERIC,
    noise_reduction_active BOOLEAN,
    sentiment_score NUMERIC,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE (agent_id, call_timestamp)
);

-- Enable Realtime for the frontend
ALTER PUBLICATION supabase_realtime ADD TABLE fact_telemetry;

-- Quarantine Table (Dead Letter Queue)
CREATE TABLE IF NOT EXISTS dead_letter_queue (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    raw_payload JSONB,
    error_message TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- View for Agent Performance Aggregations (Auto-updates dynamically without staleness)
CREATE OR REPLACE VIEW mv_agent_performance AS
SELECT 
    agent_id,
    COUNT(*) as total_calls,
    AVG(audio_latency_ms) as avg_audio_latency_ms,
    percentile_cont(0.95) within group (order by audio_latency_ms) as p95_audio_latency_ms,
    AVG(sentiment_score) as avg_sentiment_score
FROM fact_telemetry
GROUP BY agent_id;
