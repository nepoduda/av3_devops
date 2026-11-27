variable "aiven_api_token" {
  description = "Token de API da Aiven (vem do secret AIVEN_API_TOKEN)"
  type        = string
  sensitive   = true
}

variable "aiven_project" {
  description = "Nome do projeto na Aiven (vem do secret AIVEN_PROJECT)"
  type        = string
}

variable "cloud_name" {
  description = "Nuvem/região da Aiven. Se o apply reclamar, troque por uma região que ofereça o plano gratuito."
  type        = string
  default     = "google-southamerica-east1"
}

variable "pg_plan" {
  description = "Plano do PostgreSQL. CONFIRA o nome do plano gratuito na sua conta (console da Aiven > Create service)."
  type        = string
  default     = "free-1-1gb"
}

variable "service_name" {
  description = "Nome do serviço PostgreSQL"
  type        = string
  default     = "dashboard-pg"
}

variable "database_name" {
  description = "Nome do banco de dados"
  type        = string
  default     = "dashboard"
}

variable "db_username" {
  description = "Usuário de aplicação para o Postgres"
  type        = string
  default     = "dashboard_app"
}
