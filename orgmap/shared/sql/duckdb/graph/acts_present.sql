SELECT count(*) FROM information_schema.tables
WHERE table_schema = current_schema() AND table_name = 'segment_acts'
