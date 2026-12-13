SELECT response FROM llm_calls
WHERE model = ? AND prompt_version = ? AND input_hash = ?
  AND error IS NULL AND response IS NOT NULL
ORDER BY created_at DESC LIMIT 1
