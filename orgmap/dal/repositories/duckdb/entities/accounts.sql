CREATE OR REPLACE TABLE account_evidence AS
WITH identities AS (
    SELECT c.subject AS account_id,
           list(struct_pack(
               claim_id := c.claim_id, kind := c.type, name := c.value,
               strength := c.strength, grade := c.grade, msg_id := e.msg_id, quote := e.quote
           ) ORDER BY c.claim_id, e.evidence_id) AS cues
    FROM claims c JOIN evidence e USING (claim_id)
    WHERE c.section = 'identity' AND c.status = 'verified'
    GROUP BY c.subject
), lines AS (
    SELECT account_id, list(struct_pack(
        endpoint_id := endpoint_id, shared := is_shared, first_seen := first_seen,
        last_seen := last_seen, traffic := n_conversations
    ) ORDER BY endpoint_id) AS devices
    FROM endpoint_usage LEFT JOIN endpoints USING (endpoint_id) GROUP BY account_id
), ranked AS (
    SELECT src AS account_id, dst, n, minutes FROM graph_layers
    WHERE period = '' AND layer = 'comms'
    QUALIFY row_number() OVER (PARTITION BY src ORDER BY n DESC, dst) <= ?
), contacts AS (
    SELECT account_id, list(struct_pack(
        account_id := dst, calls := n, minutes := minutes
    ) ORDER BY n DESC, dst) AS peers
    FROM ranked GROUP BY account_id
)
SELECT a.account_id, to_json(struct_pack(
    handle := a.handle, display_name := a.display_name, observation := a.observation,
    seed := coalesce(s.origin = 'input', false), community := g.community,
    identity := coalesce(i.cues, []), endpoints := coalesce(l.devices, []),
    contacts := coalesce(c.peers, [])
)) AS signals
FROM accounts a LEFT JOIN identities i USING (account_id)
LEFT JOIN graph_communities g USING (account_id)
LEFT JOIN seeds s USING (account_id)
LEFT JOIN lines l USING (account_id)
LEFT JOIN contacts c USING (account_id)
