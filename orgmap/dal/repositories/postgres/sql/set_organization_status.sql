UPDATE public.organizations SET status = :status
WHERE organization_id = :organization_id
RETURNING organization_id
