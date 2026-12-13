-- The threshold controls retrieval only. Every original spelling remains visible.
CREATE TEMP TABLE name_matches AS
WITH spellings AS (
    SELECT DISTINCT cluster_id, surface_key FROM mentions
), identities AS (
    SELECT c.subject AS account_id, c.value AS account_name, c.claim_id
    FROM claims c JOIN accounts a ON a.account_id = c.subject
    WHERE c.section = 'identity' AND c.status = 'verified'
), matches AS (
    SELECT s.cluster_id, i.account_id, i.account_name, i.claim_id,
           jaro_winkler_similarity(s.surface_key, lower(nfc_normalize(i.account_name))) AS similarity
    FROM spellings s CROSS JOIN identities i
)
SELECT * FROM matches WHERE similarity >= ?
QUALIFY row_number() OVER (
    PARTITION BY cluster_id, account_id ORDER BY similarity DESC, claim_id
) = 1
