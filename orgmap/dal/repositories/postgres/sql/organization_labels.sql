SELECT organization_id, name
FROM public.organizations
WHERE status = :status AND (CAST(:name AS text) IS NULL OR name = :name)
ORDER BY name, organization_id
