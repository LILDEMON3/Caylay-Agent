SELECT to_regclass('checkpoints') IS NOT NULL
    AND to_regclass('checkpoint_blobs') IS NOT NULL
    AND to_regclass('checkpoint_writes') IS NOT NULL;
