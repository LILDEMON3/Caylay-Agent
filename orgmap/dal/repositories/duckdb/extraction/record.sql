INSERT INTO llm_calls (
    run_id, purpose, model, prompt_version, input_hash, input_tokens, output_tokens,
    latency_ms, cost, response, error, trace_id
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
