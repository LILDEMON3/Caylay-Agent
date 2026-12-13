SELECT round,status,count(*) AS n FROM work_queue
WHERE status IN ('claimed','open') GROUP BY round,status ORDER BY round,status;
