WITH totals AS (
    SELECT src, sum(n) AS calls, sum(n) FILTER (WHERE s.account_id IS NOT NULL) AS seed_calls,
           count(s.account_id) AS distinct_seeds, count(*) AS contacts,
           sum(n) FILTER (WHERE dst IN (SELECT account_id FROM graph_pool)) AS in_scope_calls
    FROM graph_layers LEFT JOIN graph_seeds s ON dst = s.account_id
    WHERE period = ? AND layer = 'comms' AND src IN (SELECT account_id FROM graph_pool)
    GROUP BY src
)
SELECT a.account_id, a.observation, a.first_queried_batch, coalesce(calls, 0),
       coalesce(seed_calls, 0), coalesce(distinct_seeds, 0), coalesce(contacts, 0),
       coalesce(in_scope_calls, 0) / nullif(calls, 0)
FROM accounts a JOIN graph_pool USING (account_id) LEFT JOIN totals ON src = a.account_id
ORDER BY a.account_id
