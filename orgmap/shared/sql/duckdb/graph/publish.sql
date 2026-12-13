INSERT INTO graph_exports SELECT ?, ? FROM graph_revision WHERE revision = ?
ON CONFLICT DO NOTHING
