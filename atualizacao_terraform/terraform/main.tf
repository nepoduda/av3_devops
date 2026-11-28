terraform {
  required_providers {
    aiven = {
      source  = "aiven/aiven"
      version = "~> 4.0"
    }
  }
}


provider "aiven" {
  api_token = var.aiven_api_token
}

# Serviço PostgreSQL gerenciado.
# O plano e a nuvem ficam em variables.tf (pg_plan e cloud_name).
resource "aiven_pg" "dashboard_db" {
  project                 = var.aiven_project
  cloud_name              = var.cloud_name
  plan                    = var.pg_plan
  service_name            = var.service_name
  maintenance_window_dow  = "sunday"
  maintenance_window_time = "03:00:00"
}

resource "aiven_pg_database" "dashboard" {
  project       = var.aiven_project
  service_name  = aiven_pg.dashboard_db.service_name
  database_name = var.database_name
}

resource "aiven_pg_user" "app_user" {
  project      = var.aiven_project
  service_name = aiven_pg.dashboard_db.service_name
  username     = var.db_username
}

