-- Include inherited privileges. A successful GRANT alone cannot prove isolation.
SELECT NOT r.rolsuper
   AND pg_catalog.has_database_privilege(r.oid, pg_catalog.current_database(), 'CONNECT')
   AND pg_catalog.has_schema_privilege(r.oid, :schema, 'USAGE')
   AND NOT pg_catalog.has_schema_privilege(r.oid, :schema, 'CREATE')
   AND NOT pg_catalog.has_schema_privilege(r.oid, :other_schema, 'USAGE,CREATE')
FROM pg_catalog.pg_roles AS r
WHERE r.rolname = :runtime_role
