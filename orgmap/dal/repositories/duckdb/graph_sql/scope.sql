CREATE OR REPLACE TEMP TABLE graph_seeds AS
SELECT account_id FROM seeds WHERE origin = 'input' AND $seeds IS NULL
UNION SELECT unnest($seeds::VARCHAR[])
