terraform {
  required_version = ">= 1.7.2"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 6.24"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }
}

provider "google" {
  project = var.project_id
  region  = var.region
}


resource "google_sql_database_instance" "lab" {
  name             = "postgres-lab-vazamento"
  database_version = "POSTGRES_17"
  region           = var.region

  settings {
    tier              = "db-f1-micro" # menor/mais barato tier disponivel pro Postgres
    edition           = "ENTERPRISE"
    availability_type = "ZONAL" # sem HA, mais barato
    disk_size         = 10
    disk_type         = "PD_HDD"
    disk_autoresize   = false

    ip_configuration {
      ipv4_enabled = true

      authorized_networks {
        name  = "meu-ip"
        value = var.my_ip
      }
    }

    # Query Insights: feature nativa do Cloud SQL pra analise de queries -
    # e o que alimenta as metricas de "Consultas Mais Pesadas"
    insights_config {
      query_insights_enabled = true
      query_plans_per_minute = 5
      query_string_length    = 1024
    }

    backup_configuration {
      enabled = false # sem backup, e so lab
    }
  }

  deletion_protection = false # facilita o "terraform destroy" no final
}

resource "google_sql_database" "lab_db" {
  name     = "labdb"
  instance = google_sql_database_instance.lab.name
}

# Senha do superusuario "postgres" (precisamos dela pro psql/setup.sql)
resource "random_password" "postgres_admin" {
  length  = 20
  special = false
}

resource "google_sql_user" "postgres_admin" {
  name     = "postgres"
  instance = google_sql_database_instance.lab.name
  password = random_password.postgres_admin.result
}

# Usuario dedicado pro postgres_exporter (boa pratica: nunca usar o superuser pra isso)
resource "random_password" "exporter" {
  length  = 20
  special = false
}

resource "google_sql_user" "exporter" {
  name     = "postgres_exporter"
  instance = google_sql_database_instance.lab.name
  password = random_password.exporter.result
}
