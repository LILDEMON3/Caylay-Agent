WITH latest AS (
    SELECT DISTINCT ON (snapshot_id,target_id,rater)
           snapshot_id,target_id,rater,label
    FROM ratings WHERE target_type='node'
    ORDER BY snapshot_id,target_id,rater,created_at DESC,rating_id DESC
)
SELECT array_agg(label) FROM latest WHERE label<>'cant_tell'
GROUP BY snapshot_id,target_id HAVING count(*)>1
