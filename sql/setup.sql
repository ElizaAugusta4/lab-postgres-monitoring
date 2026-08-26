-- Rode isso depois do terraform apply, conectado no banco 'postgres':
-- psql "host=<instance_public_ip> user=postgres dbname=postgres sslmode=require"
--
-- IMPORTANTE: extensoes sao por banco de dados, nao globais na instancia.
-- O postgres_exporter conecta no 'labdb', entao pg_stat_statements precisa
-- ser criada especificamente la - por isso ela NAO esta neste arquivo.
-- Ela foi movida para o schema.sql, que ja roda conectado no labdb.

GRANT pg_monitor TO postgres_exporter;
GRANT CONNECT ON DATABASE labdb TO postgres_exporter;
