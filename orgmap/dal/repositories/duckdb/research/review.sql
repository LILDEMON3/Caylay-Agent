UPDATE verdicts SET status=$state,checker_result=$checker,confidence=$confidence
WHERE verdict_id=$verdict AND status='pending' RETURNING verdict_id;
