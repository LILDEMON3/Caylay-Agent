-- Put pg_temp last to prevent temporary tables from shadowing the selected schema.
SELECT pg_catalog.set_config(
    'search_path', pg_catalog.quote_ident(:schema) || ', pg_temp', true
)
