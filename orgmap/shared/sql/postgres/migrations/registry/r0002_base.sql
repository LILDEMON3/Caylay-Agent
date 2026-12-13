CREATE TABLE public.base_versions (
    base_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    kind text NOT NULL CHECK (kind IN ('prompt','skill')),
    name text NOT NULL CHECK (name NOT IN ('extractor','org-overlay')),
    body text NOT NULL CHECK (btrim(body) <> ''),
    purpose text NOT NULL CHECK (btrim(purpose) <> ''),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
GRANT SELECT ON public.base_versions TO orgmap_registry_reader;
