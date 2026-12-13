-- Verifies SELECT access even before the first route has been registered.
SELECT count(*) FROM public.organizations WHERE false
