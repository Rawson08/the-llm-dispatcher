output "resource_group" {
  value = azurerm_resource_group.main.name
}

output "catalog" {
  description = "Dispatcher catalog for this deployment. Save it to a git-ignored file and point DISPATCHER_CATALOG at it."
  value       = local.catalog
}

output "foundry_api_key" {
  description = "Goes in .env as AZURE_FOUNDRY_API_KEY."
  value       = azurerm_cognitive_account.foundry.primary_access_key
  sensitive   = true
}

output "app_url" {
  value = var.deploy_container_app ? "https://${azurerm_container_app.dispatcher[0].ingress[0].fqdn}" : null
}

output "dispatcher_api_key" {
  description = "Clients of the hosted app send this as a bearer token."
  value       = var.deploy_container_app ? random_password.dispatcher_key[0].result : null
  sensitive   = true
}
