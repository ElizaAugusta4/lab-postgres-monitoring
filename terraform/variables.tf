variable "project_id" {
  type        = string
  description = "ID do seu projeto no GCP (ex: meu-projeto-lab-123456)"
}

variable "region" {
  type        = string
  description = "Regiao do GCP"
  default     = "southamerica-east1" # troque pela regiao mais proxima de voce
}

variable "my_ip" {
  type        = string
  description = "Seu IP publico no formato x.x.x.x/32 - descubra em https://api.ipify.org"
}
