SELECT name FROM public.organizations
WHERE organization_id = :organization_id AND status = 'active';
