WITH remove_writes AS (
    DELETE FROM checkpoint_writes WHERE starts_with(thread_id,CAST(:run_id AS text)||'/')
), remove_blobs AS (
    DELETE FROM checkpoint_blobs WHERE starts_with(thread_id,CAST(:run_id AS text)||'/')
)
DELETE FROM checkpoints WHERE starts_with(thread_id,CAST(:run_id AS text)||'/');
