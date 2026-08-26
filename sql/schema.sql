-- Rode isso conectado no banco 'labdb':
-- psql "host=<instance_public_ip> user=postgres dbname=labdb sslmode=require"

-- pg_stat_statements precisa ser criada aqui (no labdb), nao no setup.sql,
-- porque extensoes sao por banco de dados.
CREATE EXTENSION IF NOT EXISTS pg_stat_statements;

CREATE TABLE IF NOT EXISTS orders (
    id          SERIAL PRIMARY KEY,
    status      INT,
    updated_at  TIMESTAMPTZ DEFAULT now()
);

-- Popula com 100 mil linhas, pra dar volume o suficiente pra CPU reagir de verdade
INSERT INTO orders (status)
SELECT (random() * 5)::int
FROM generate_series(1, 100000);

GRANT SELECT ON orders TO postgres_exporter;
