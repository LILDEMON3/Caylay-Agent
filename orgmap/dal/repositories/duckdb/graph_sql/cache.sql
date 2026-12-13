INSERT INTO graph_metrics SELECT revision, ?, ?, ?, ? FROM graph_revision WHERE revision = ?
ON CONFLICT DO NOTHING
