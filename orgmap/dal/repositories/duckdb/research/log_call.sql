INSERT INTO agent_tool_calls(agent_id,tool,input_hash,duration_ms,outcome,trace_id)
VALUES ($actor,$tool,$digest,$duration,$outcome,$trace);
