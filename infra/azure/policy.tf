# Guardrails on the resource group. Azure can take 15 minutes or more to start enforcing them.

resource "azurerm_resource_group_policy_assignment" "locations" {
  name                 = "allowed-locations"
  resource_group_id    = azurerm_resource_group.main.id
  policy_definition_id = "/providers/Microsoft.Authorization/policyDefinitions/e56962a6-4747-49cd-b67b-bf8b01975c4c" # built-in: Allowed locations
  parameters           = jsonencode({ listOfAllowedLocations = { value = [var.location] } })
}

resource "azurerm_resource_group_policy_assignment" "resource_types" {
  name                 = "allowed-resource-types"
  resource_group_id    = azurerm_resource_group.main.id
  policy_definition_id = "/providers/Microsoft.Authorization/policyDefinitions/a08ec900-254a-4555-9bf5-e42af04b5c5c" # built-in: Allowed resource types
  parameters = jsonencode({
    listOfResourceTypesAllowed = {
      value = [
        "Microsoft.CognitiveServices/accounts",
        "Microsoft.CognitiveServices/accounts/projects",
        "Microsoft.App/managedEnvironments",
        "Microsoft.App/containerApps",
      ]
    }
  })
}

resource "azurerm_policy_definition" "models" {
  name         = "llm-dispatcher-allowed-model"
  display_name = "llm-dispatcher: only the approved model, only pay-per-token"
  policy_type  = "Custom"
  mode         = "All"

  policy_rule = jsonencode({
    if = {
      allOf = [
        { field = "type", equals = "Microsoft.CognitiveServices/accounts/deployments" },
        {
          anyOf = [
            { field = "Microsoft.CognitiveServices/accounts/deployments/model.name", notEquals = var.model_name },
            { field = "Microsoft.CognitiveServices/accounts/deployments/sku.name", notEquals = var.model_sku },
          ]
        },
      ]
    }
    then = { effect = "deny" }
  })
}

resource "azurerm_resource_group_policy_assignment" "models" {
  name                 = "allowed-model"
  resource_group_id    = azurerm_resource_group.main.id
  policy_definition_id = azurerm_policy_definition.models.id
}
