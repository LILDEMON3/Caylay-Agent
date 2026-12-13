UPDATE mention_groups SET cluster_id=$target
WHERE cluster_id=$cluster AND mention_id IN (SELECT unnest($ids));
