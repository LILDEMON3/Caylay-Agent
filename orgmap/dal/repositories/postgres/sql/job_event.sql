-- Delivered on commit. No run identifiers or payloads on the shared channel.
SELECT pg_notify('orgmap_jobs', current_schema())
