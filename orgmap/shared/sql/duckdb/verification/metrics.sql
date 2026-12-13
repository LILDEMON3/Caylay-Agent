WITH counts AS (
    SELECT extractor_id, prompt_version, source, reject_reason, count(*) AS n
    FROM claims GROUP BY ALL
), totals AS (
    SELECT *, sum(n) OVER cohort AS total,
        coalesce(sum(n) FILTER (WHERE reject_reason IS NOT NULL) OVER cohort, 0) AS rejected
    FROM counts WINDOW cohort AS (PARTITION BY extractor_id, prompt_version, source)
)
SELECT extractor_id, prompt_version, source, reject_reason, n, total, rejected,
       rejected / total AS rejection_rate,
       CASE WHEN reject_reason IS NOT NULL THEN n / total ELSE 0 END AS reason_rate
FROM totals ORDER BY extractor_id, prompt_version, source, reject_reason
