# Lab: reproduzindo um incidente clássico de "idle in transaction" no Postgres

Mini-projeto de estudo pra entender, na prática, um problema clássico (e
traiçoeiro) de operação de banco de dados: uma transação pendurada
(`idle in transaction`) travando o autovacuum e fazendo a CPU do banco
subir progressivamente ao longo do tempo.

## O que esse laboratório demonstra

- Como um `BEGIN` sem `COMMIT`/`ROLLBACK` impede o autovacuum de limpar
  tuplas mortas (MVCC na prática, não só na teoria)
- Como configurar um dashboard de monitoramento para identificar vazamento
- Como escrever infraestrutura como código (Terraform) pro Cloud SQL

⚠️ **Sobre custo**: a instância usa o menor tier possível (`db-f1-micro`,
sem HA, sem backup), mas ainda assim consome créditos de nuvem enquanto
estiver rodando. **Não esqueça o passo 7 (destruir tudo)** no final.

## Pré-requisitos

- Terraform instalado
- Docker + Docker Compose instalados
- `gcloud` autenticado (`gcloud auth application-default login`)
- Um cliente Postgres (via `psql` local, ou via Docker - veja abaixo)

## 1. Provisionar o banco (Terraform)

```bash
cd terraform
cp terraform.tfvars.example terraform.tfvars
# edite terraform.tfvars com seu project_id e seu IP (https://api.ipify.org)

terraform init
terraform apply
```

Guarde as saídas:
```bash
terraform output instance_public_ip
terraform output -raw postgres_admin_password
terraform output -raw exporter_password
```

## 2. Preparar o banco

Se você tiver `psql` instalado localmente, pode rodar direto. Se não
tiver (meu caso, no Windows), dá pra usar a imagem oficial do Postgres
via Docker, sem instalar nada:

```bash
# banco 'postgres' - cria as permissoes do usuario do exporter
docker run -it --rm -v "$(pwd)/../sql:/sql" postgres:17 \
  psql "host=<instance_public_ip> user=postgres dbname=postgres sslmode=require" \
  -f /sql/setup.sql

# banco 'labdb' - cria a extensao pg_stat_statements, a tabela e os dados
docker run -it --rm -v "$(pwd)/../sql:/sql" postgres:17 \
  psql "host=<instance_public_ip> user=postgres dbname=labdb sslmode=require" \
  -f /sql/schema.sql
```

> No Git Bash / Windows, prefixe os comandos com `MSYS_NO_PATHCONV=1` pra
> evitar que o caminho `/sql` seja "traduzido" incorretamente para um
> caminho do Windows.

## 3. Subir o monitoramento local

```bash
cd docker
cp .env.example .env
# edite o .env com o IP publico e a senha do postgres_exporter

docker compose up -d
```

Acesse:
- Prometheus: http://localhost:9090
- Grafana: http://localhost:3000 (login `admin` / `admin`)

O datasource do Prometheus já vem provisionado automaticamente. Importe
o dashboard pronto em `docker/grafana-dashboard-lab.json`
(Dashboards → New → Import).

⚠️ Os nomes exatos de métrica do `postgres_exporter` variam por versão.
Se algum painel aparecer "No data", confira o nome real com:
```bash
curl -s http://localhost:9187/metrics | grep <parte_do_nome>
```

## 4. Rodar a simulação do bug

Sem Python instalado, dá pra rodar via Docker também:

```bash
cd scripts
docker run -it --rm -v "$(pwd):/app" -w /app python:3.12-slim \
  bash -c "pip install -q -r requirements.txt && python simulate_leak.py \
    --host <instance_public_ip> --password <senha_postgres> \
    --leak-interval 20 --leak-duration 300 --duration-min 30"
```

Isso gera tráfego normal de `UPDATE` na tabela `orders`, e a cada 20s
abre uma nova transação que fica presa por 5 minutos antes de fechar.

## 5. Observar no Grafana

Deixe os painéis abertos com refresh automático e acompanhe:
1. `idle in transaction` subir e ficar num patamar alto
2. `n_dead_tup` da tabela `orders` crescer continuamente
3. "segundos desde o último autovacuum" crescer sem nunca resetar

## 6. Aplicar a correção e ver a recuperação

No `terraform/main.tf`, adicione ao `settings` da instância:

```hcl
    database_flags {
      name  = "idle_in_transaction_session_timeout"
      value = "60000" # 60s, agressivo de proposito pro lab
    }
```

```bash
terraform apply
```

Rode o `simulate_leak.py` de novo e observe: agora o Postgres mata sozinho
qualquer transação presa por mais de 60s — o gráfico de `idle in
transaction` nunca mais fica alto por muito tempo, e o `n_dead_tup` para
de crescer sem controle.

## 7. Destruir tudo (não esqueça!)

```bash
cd docker && docker compose down -v
cd ../terraform && terraform destroy
```


