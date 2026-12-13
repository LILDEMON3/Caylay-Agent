SELECT person_id,kind,display_name FROM persons
WHERE person_id=$person AND merged_into IS NULL;
