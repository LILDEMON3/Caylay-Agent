CREATE VIEW IF NOT EXISTS v_pair_stats AS
SELECT least(account_a,account_b) AS a,greatest(account_a,account_b) AS b,
       count(DISTINCT conversation_id) AS n,sum(conversations.duration_s)/60 AS minutes,
       countif(starter_account=least(account_a,account_b)) AS a_started,
       countif(starter_account=greatest(account_a,account_b)) AS b_started
FROM conversations JOIN conversation_meta USING(conversation_id)
WHERE eligible GROUP BY 1,2;
CREATE VIEW IF NOT EXISTS v_person_contacts AS
SELECT a AS person_id,b AS contact,n,minutes,a_started AS outgoing,b_started AS incoming
FROM v_pair_stats UNION ALL SELECT b,a,n,minutes,b_started,a_started FROM v_pair_stats;
CREATE VIEW IF NOT EXISTS v_person_claims AS
SELECT subject AS person_id,object,type,value,grade,e.msg_id,e.quote
FROM claims c JOIN evidence e USING(claim_id) WHERE c.status='verified';
CREATE VIEW IF NOT EXISTS v_mentions_of AS
SELECT m.mention_id,g.cluster_id,l.person_id,m.msg_id,m.surface_text,m.mentioner,
       m.addressee,c.started_at,s.text AS quote
FROM mentions m JOIN mention_groups g USING(mention_id)
LEFT JOIN cluster_links l ON l.cluster_id=g.cluster_id
JOIN transcript_segments s ON s.msg_id=m.msg_id
JOIN conversations c ON c.conversation_id=s.conversation_id;
CREATE VIEW IF NOT EXISTS v_mention_candidates AS
SELECT DISTINCT g.cluster_id,m.cluster_id AS original_cluster_id,mc.surface_text,signals
FROM mention_groups g JOIN mentions m USING(mention_id)
JOIN mention_candidates mc ON mc.cluster_id=m.cluster_id;
CREATE VIEW IF NOT EXISTS v_shared_endpoints AS
SELECT x.account_id AS person_id,y.account_id AS contact,x.endpoint_id,e.n_accounts,e.is_shared
FROM endpoint_usage x JOIN endpoint_usage y ON x.endpoint_id=y.endpoint_id
JOIN endpoints e ON e.endpoint_id=x.endpoint_id WHERE x.account_id<>y.account_id;
CREATE VIEW IF NOT EXISTS v_observation AS
SELECT account_id AS person_id,observation,first_queried_batch,origin
FROM accounts LEFT JOIN seeds USING(account_id);
