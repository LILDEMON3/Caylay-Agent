WITH tokens AS (
    SELECT msg_id,speaker_account,text,lower(text) AS folded,lower($query) AS term
    FROM transcript_segments JOIN conversation_meta USING(conversation_id) WHERE eligible
), ranked AS (
    SELECT *,strpos(folded,term) AS pos,
           CASE WHEN contains(folded,term) THEN 1 ELSE
           list_unique(list_intersect(
                list_transform(range(1,length(term)-1),lambda i: substr(term,i,3)),
                list_transform(range(1,length(folded)-1),lambda i: substr(folded,i,3))
           )) / greatest(1,length(term)-2) END AS similarity
    FROM tokens
)
SELECT msg_id,speaker_account,substr(text,greatest(1,pos-80),300) AS snippet,similarity
FROM ranked WHERE pos>0 OR similarity >= $threshold
ORDER BY similarity DESC,msg_id LIMIT 50 OFFSET $offset;
