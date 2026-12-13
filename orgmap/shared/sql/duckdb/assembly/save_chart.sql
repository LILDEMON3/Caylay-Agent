INSERT INTO research_state(name,content) VALUES ('organization_chart',?)
ON CONFLICT(name) DO UPDATE SET content=excluded.content;
