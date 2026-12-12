-- The database assigns disabled status. An existing route must never be overwritten.
INSERT INTO public.organizations
    (organization_id, name, db_host, db_port, db_name, test_user, prod_user)
VALUES
    (:organization_id, :name, :db_host, :db_port, :db_name, :test_user, :prod_user)
