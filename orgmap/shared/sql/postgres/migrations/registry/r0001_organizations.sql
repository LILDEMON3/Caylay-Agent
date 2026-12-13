CREATE TABLE public.organizations (
    organization_id text PRIMARY KEY CHECK (organization_id ~ '[^[:space:]]'),
    name text NOT NULL CHECK (btrim(name) <> ''),
    db_host text NOT NULL CHECK (btrim(db_host) <> ''),
    db_port integer NOT NULL CHECK (db_port BETWEEN 1 AND 65535),
    db_name text NOT NULL CHECK (btrim(db_name) <> ''),
    test_user text NOT NULL CHECK (btrim(test_user) <> ''),
    prod_user text NOT NULL CHECK (btrim(prod_user) <> ''),
    status text NOT NULL DEFAULT 'disabled' CHECK (status IN ('disabled', 'active')),
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (test_user <> prod_user)
);

CREATE UNIQUE INDEX organizations_endpoint
    ON public.organizations (lower(db_host), db_port, db_name);

-- Grant only the reads needed for routing and checking the installed revision.
GRANT SELECT ON public.organizations, public.alembic_version TO orgmap_registry_reader;
