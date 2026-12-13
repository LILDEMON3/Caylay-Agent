INSERT INTO graph_communities
SELECT key, value::INTEGER FROM json_each(?) ON CONFLICT DO UPDATE SET community = excluded.community
