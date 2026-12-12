CREATE TEMP TABLE incoming AS
SELECT *,
       CASE direction WHEN 'outgoing' THEN account_a ELSE account_b END AS starter_account,
       epoch(ended_at - started_at) AS duration_s
FROM (
    SELECT item.* , ord
    FROM unnest(from_json($rows::JSON, '[
        {"conversation_id":"VARCHAR","account_a":"VARCHAR","account_b":"VARCHAR",
        "endpoint_a":"VARCHAR","endpoint_b":"VARCHAR","direction":"VARCHAR",
        "started_at":"TIMESTAMPTZ","ended_at":"TIMESTAMPTZ"}
    ]')) WITH ORDINALITY AS t(item, ord)
);
