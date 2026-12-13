SELECT (SELECT count(*) FROM accounts) AS accounts,
       (SELECT count(*) FROM conversations) AS conversations,
       (SELECT count(*) FROM transcript_segments) AS segments,
       (SELECT count(*) FROM transcript_jobs WHERE NOT done) AS pending,
       (SELECT count(*) FROM conversations WHERE starter_account IS NULL) AS conflicts;
