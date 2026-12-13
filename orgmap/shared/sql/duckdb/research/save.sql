INSERT INTO verdicts(person_id,question,value,confidence,reasoning,evidence,
                     alternatives,trace_id,item_id,status,checker_result)
VALUES ($person,$question,$value,$confidence,$reasoning,$evidence,
        $alternatives,$trace,$item,$state,$checker)
RETURNING verdict_id;
