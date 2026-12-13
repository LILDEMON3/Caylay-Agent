SELECT result FROM graph_metrics JOIN graph_revision USING (revision) WHERE params_hash = ?
