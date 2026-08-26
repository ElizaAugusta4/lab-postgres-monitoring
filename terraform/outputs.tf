output "instance_public_ip" {
  description = "IP publico da instancia - use no psql e no docker-compose"
  value       = google_sql_database_instance.lab.public_ip_address
}

output "postgres_admin_password" {
  description = "Senha do superusuario postgres"
  value       = random_password.postgres_admin.result
  sensitive   = true
}

output "exporter_password" {
  description = "Senha do usuario postgres_exporter"
  value       = random_password.exporter.result
  sensitive   = true
}
