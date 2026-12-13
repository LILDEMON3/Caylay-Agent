-- Chat history belongs in the expiring checkpoint. Keep only usage and hashes here.
INSERT INTO llm_calls (
    run_id,purpose,model,prompt_version,input_hash,input_tokens,output_tokens,
    latency_ms,cost,error,trace_id
) VALUES (
    $run_id,$purpose,$model,$version,$digest,$prompt,$completion,$latency,$cost,$error,$trace
);
