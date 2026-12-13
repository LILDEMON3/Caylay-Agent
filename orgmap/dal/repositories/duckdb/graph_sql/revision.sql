CREATE OR REPLACE TABLE graph_revision AS
SELECT uuid()::VARCHAR AS revision, ?::VARCHAR AS act_version
