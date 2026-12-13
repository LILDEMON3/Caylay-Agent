SELECT purpose, model, prompt_version, count(*) calls, count(error) errors,
       sum(input_tokens) input_tokens, sum(output_tokens) output_tokens,
       count(*) FILTER (WHERE cost IS NULL) unpriced_calls, sum(cost) known_cost
FROM llm_calls GROUP BY ALL ORDER BY purpose, model, prompt_version
