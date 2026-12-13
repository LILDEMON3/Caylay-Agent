CREATE TABLE IF NOT EXISTS agent_tool_calls (
    call_id UUID PRIMARY KEY DEFAULT uuid(), agent_id VARCHAR, tool VARCHAR,
    input_hash VARCHAR, duration_ms DOUBLE, outcome VARCHAR, trace_id VARCHAR,
    created_at TIMESTAMPTZ DEFAULT current_timestamp
);
CREATE VIEW IF NOT EXISTS sql_audit AS
SELECT * FROM agent_tool_calls WHERE tool = 'sql_query';
