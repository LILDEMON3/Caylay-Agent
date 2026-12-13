-- Operators must be able to initialize disabled routes before activation.
SELECT db_host, db_port, db_name, test_user, prod_user
FROM public.organizations
WHERE organization_id = :organization_id
