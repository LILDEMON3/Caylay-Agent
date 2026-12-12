SELECT organization_id, name, db_host, db_port, db_name, test_user, prod_user, status
FROM public.organizations
WHERE organization_id = :organization_id AND status = :status
