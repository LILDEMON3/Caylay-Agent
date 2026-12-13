CREATE TABLE IF NOT EXISTS graph_edges (
    layer VARCHAR NOT NULL,
    params_hash VARCHAR NOT NULL,
    src VARCHAR NOT NULL,
    dst VARCHAR NOT NULL,
    weight DOUBLE NOT NULL,
    n BIGINT NOT NULL CHECK (n >= 0),
    minutes DOUBLE NOT NULL CHECK (minutes >= 0),
    PRIMARY KEY (layer, params_hash, src, dst)
)
