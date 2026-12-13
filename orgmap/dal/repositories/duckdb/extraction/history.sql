CREATE TABLE IF NOT EXISTS llm_calls (
    call_id UUID DEFAULT uuid() PRIMARY KEY, run_id VARCHAR, purpose VARCHAR,
    model VARCHAR, prompt_version VARCHAR, input_hash VARCHAR, input_tokens BIGINT,
    output_tokens BIGINT, latency_ms BIGINT, cost DOUBLE, response VARCHAR,
    error VARCHAR, trace_id VARCHAR, created_at TIMESTAMPTZ DEFAULT now()
);
CREATE INDEX IF NOT EXISTS response_key ON llm_calls(input_hash);
