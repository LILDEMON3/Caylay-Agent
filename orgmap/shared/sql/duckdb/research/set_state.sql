INSERT INTO research_state VALUES ($name,$content) ON CONFLICT(name) DO UPDATE SET content=excluded.content;
