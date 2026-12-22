locals {
  tags = { project = "the-llm-dispatcher", lifetime = "temporary" }

  # The dispatcher's catalog for this deployment. Built here so the endpoint never lands in models.json.
  catalog = jsonencode({
    providers = {
      foundry = {
        baseUrl                = "https://${azurerm_cognitive_account.foundry.custom_subdomain_name}.openai.azure.com/openai/v1"
        apiKeyEnv              = "AZURE_FOUNDRY_API_KEY"
        useMaxCompletionTokens = true
      }
    }
    models = [{
      id        = "foundry/${var.model_name}"
      provider  = "foundry"
      model     = var.model_name
      name      = "${var.model_name} (Foundry)"
      tier      = 1
      price     = { input = 0.15, output = 0.6 } # gpt-oss-120b Global, Azure retail prices 2026-12-22
      context   = 131072
      maxOutput = 32768
      vision    = false
      tools     = true
      effort    = ["low", "medium", "high"]
    }]
  })
}

resource "random_string" "suffix" {
  length  = 6
  upper   = false
  special = false
}

resource "azurerm_resource_group" "main" {
  name     = "rg-llm-dispatcher-dev"
  location = var.location
  tags     = local.tags
}

# --- The Foundry resource. Costs nothing by itself; only tokens are billed.

resource "azurerm_cognitive_account" "foundry" {
  name                       = "llm-dispatcher-${random_string.suffix.result}"
  custom_subdomain_name      = "llm-dispatcher-${random_string.suffix.result}"
  resource_group_name        = azurerm_resource_group.main.name
  location                   = azurerm_resource_group.main.location
  kind                       = "AIServices"
  sku_name                   = "S0"
  project_management_enabled = true
  tags                       = local.tags

  identity {
    type = "SystemAssigned"
  }

  depends_on = [
    azurerm_resource_group_policy_assignment.locations,
    azurerm_resource_group_policy_assignment.resource_types,
    azurerm_resource_group_policy_assignment.models,
  ]
}

resource "azurerm_cognitive_deployment" "model" {
  count                = var.deploy_model ? 1 : 0
  name                 = var.model_name
  cognitive_account_id = azurerm_cognitive_account.foundry.id

  model {
    format = var.model_format
    name   = var.model_name
  }

  sku {
    name     = var.model_sku # pay per token; "Provisioned" SKUs bill by the hour
    capacity = var.tokens_per_minute_thousands
  }
}
