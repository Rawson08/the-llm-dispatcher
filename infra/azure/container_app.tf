# Optional hosting. Scales to zero when idle, and never beyond one small container.

resource "random_password" "dispatcher_key" {
  count   = var.deploy_container_app ? 1 : 0
  length  = 40
  special = false
}

resource "azurerm_container_app_environment" "main" {
  count               = var.deploy_container_app ? 1 : 0
  name                = "llm-dispatcher-env"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  tags                = local.tags
  # No Log Analytics workspace: logs are streamed only, which avoids ingestion charges.

  depends_on = [
    azurerm_resource_group_policy_assignment.locations,
    azurerm_resource_group_policy_assignment.resource_types,
  ]
}

resource "azurerm_container_app" "dispatcher" {
  count                        = var.deploy_container_app ? 1 : 0
  name                         = "llm-dispatcher"
  resource_group_name          = azurerm_resource_group.main.name
  container_app_environment_id = azurerm_container_app_environment.main[0].id
  revision_mode                = "Single"
  tags                         = local.tags

  secret {
    name  = "foundry-key"
    value = azurerm_cognitive_account.foundry.primary_access_key
  }
  secret {
    name  = "dispatcher-key"
    value = random_password.dispatcher_key[0].result
  }
  secret {
    name  = "models-json"
    value = local.catalog
  }

  ingress {
    external_enabled = true # public URL, so DISPATCHER_API_KEY below is required
    target_port      = 8787
    traffic_weight {
      latest_revision = true
      percentage      = 100
    }
  }

  template {
    min_replicas = 0
    max_replicas = 1

    volume {
      name         = "config"
      storage_type = "Secret" # each secret appears as a file with the secret's name
    }

    container {
      name   = "dispatcher"
      image  = var.container_image
      cpu    = 0.25
      memory = "0.5Gi"

      env {
        name        = "AZURE_FOUNDRY_API_KEY"
        secret_name = "foundry-key"
      }
      env {
        name        = "DISPATCHER_API_KEY"
        secret_name = "dispatcher-key"
      }
      env {
        name  = "DISPATCHER_CATALOG"
        value = "/etc/dispatcher/models-json"
      }

      volume_mounts {
        name = "config"
        path = "/etc/dispatcher"
      }

      liveness_probe {
        transport = "HTTP"
        port      = 8787
        path      = "/livez"
      }
      readiness_probe {
        transport = "HTTP"
        port      = 8787
        path      = "/readyz"
      }
    }
  }
}
