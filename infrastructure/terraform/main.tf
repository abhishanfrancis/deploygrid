locals {
  name = "deploygrid-${var.environment}"
  tags = {
    project     = "DeployGrid"
    environment = var.environment
    managed_by  = "Terraform"
  }
}

resource "azurerm_resource_group" "app" {
  name     = "rg-${local.name}"
  location = var.location
  tags     = local.tags
}

resource "azurerm_log_analytics_workspace" "app" {
  name                = "log-${local.name}"
  location            = azurerm_resource_group.app.location
  resource_group_name = azurerm_resource_group.app.name
  sku                 = "PerGB2018"
  retention_in_days   = 30
  daily_quota_gb      = 0.5
  tags                = local.tags
}

resource "azurerm_container_app_environment" "app" {
  name                       = "cae-${local.name}"
  location                   = azurerm_resource_group.app.location
  resource_group_name        = azurerm_resource_group.app.name
  log_analytics_workspace_id = azurerm_log_analytics_workspace.app.id
  tags                       = local.tags
}

resource "azurerm_container_app" "app" {
  name                         = "ca-${local.name}"
  container_app_environment_id = azurerm_container_app_environment.app.id
  resource_group_name          = azurerm_resource_group.app.name
  revision_mode                = "Single"
  tags                         = local.tags

  lifecycle {
    precondition {
      condition     = (var.ghcr_username == "") == (var.ghcr_token == "")
      error_message = "Provide both GHCR credentials for private packages or omit both for public ones."
    }
  }

  dynamic "secret" {
    for_each = var.ghcr_username == "" ? [] : ["ghcr-pull"]
    content {
      name  = secret.value
      value = var.ghcr_token
    }
  }

  dynamic "registry" {
    for_each = var.ghcr_username == "" ? [] : ["ghcr-pull"]
    content {
      server               = "ghcr.io"
      username             = var.ghcr_username
      password_secret_name = registry.value
    }
  }

  template {
    min_replicas = 0
    max_replicas = 1
    container {
      name   = "app"
      image  = var.image
      cpu    = 0.25
      memory = "0.5Gi"

      env {
        name  = "DEPLOYGRID_ENVIRONMENT"
        value = var.environment
      }

      readiness_probe {
        transport        = "HTTP"
        port             = var.port
        path             = var.health_path
        interval_seconds = 5
      }

      liveness_probe {
        transport        = "HTTP"
        port             = var.port
        path             = var.health_path
        initial_delay    = 15
        interval_seconds = 15
      }
    }
  }

  ingress {
    external_enabled           = true
    allow_insecure_connections = false
    target_port                = var.port
    traffic_weight {
      latest_revision = true
      percentage      = 100
    }
  }
}
