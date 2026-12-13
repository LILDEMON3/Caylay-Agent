SELECT CASE WHEN account_a=$person THEN account_b ELSE account_a END AS contact,
       speaker_account,act,count(*) AS n FROM segment_acts JOIN transcript_segments USING(msg_id)
JOIN conversations ON conversations.conversation_id=segment_acts.conversation_id
WHERE account_a=$person OR account_b=$person GROUP BY 1,2,3 ORDER BY n DESC LIMIT 25;
