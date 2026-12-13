CREATE OR REPLACE TABLE mention_candidates AS
WITH examples AS (
    SELECT cluster_id, first(surface_text ORDER BY mention_id) AS surface_text,
        list(struct_pack(
            mention_id := mention_id, surface := surface_text, normalized := surface_key,
            spelling_group := cluster_key, hints := hints, note := note,
            speaker := mentioner, addressee := addressee, msg_id := msg_id,
            quote := quote, match := match, started_at := started_at
        ) ORDER BY started_at, mention_id) AS references_seen
    FROM mentions GROUP BY cluster_id
), speakers AS (
    SELECT m.cluster_id, list(struct_pack(
        account_id := m.mentioner, community := g.community,
        seed := coalesce(s.origin = 'input', false), shared_with_mentioners := x.devices
    ) ORDER BY m.mentioner) AS mentioners
    FROM (SELECT DISTINCT cluster_id, mentioner FROM mentions WHERE mentioner IS NOT NULL) m
    LEFT JOIN graph_communities g ON g.account_id = m.mentioner
    LEFT JOIN seeds s ON s.account_id = m.mentioner
    LEFT JOIN shared_lines x ON x.cluster_id = m.cluster_id AND x.account_id = m.mentioner
    GROUP BY m.cluster_id
), co_mentions AS (
    SELECT x.cluster_id, list(DISTINCT y.surface_text ORDER BY y.surface_text) AS names_seen
    FROM mentions x JOIN mentions y USING (conversation_id)
    WHERE x.cluster_id <> y.cluster_id GROUP BY x.cluster_id
), pool AS (
    SELECT cluster_id, account_id FROM name_matches
    UNION SELECT cluster_id, account_id FROM nearby
    UNION SELECT cluster_id, account_id FROM shared_lines
), candidates AS (
    SELECT p.cluster_id, list(struct_pack(
        account_id := p.account_id, name := n.account_name, similarity := n.similarity,
        identity_claim := n.claim_id, nearby_conversations := t.conversations,
        closest_seconds := t.closest_seconds, contacted := t.contacted,
        shared_endpoints := x.devices, observation := a.observation, community := g.community
    ) ORDER BY n.similarity DESC NULLS LAST, p.account_id) AS accounts
    FROM pool p LEFT JOIN name_matches n USING (cluster_id, account_id)
    LEFT JOIN nearby t USING (cluster_id, account_id)
    LEFT JOIN shared_lines x USING (cluster_id, account_id)
    LEFT JOIN accounts a USING (account_id)
    LEFT JOIN graph_communities g USING (account_id)
    GROUP BY p.cluster_id
)
SELECT cluster_id, e.surface_text, to_json(struct_pack(
    mentions := e.references_seen, mentioners := coalesce(s.mentioners, []),
    co_mentions := coalesce(m.names_seen, []), candidates := coalesce(c.accounts, [])
)) AS signals
FROM examples e LEFT JOIN speakers s USING (cluster_id)
LEFT JOIN co_mentions m USING (cluster_id) LEFT JOIN candidates c USING (cluster_id)
