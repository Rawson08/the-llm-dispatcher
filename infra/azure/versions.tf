terraform {
  required_version = ">= 1.9"
  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 5.16"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.9"
    }
  }
}

provider "azurerm" {
  subscription_id = var.subscription_id

  # Free, but note: registration happens on the first `terraform plan`, not only on apply.
  resource_providers_to_register = ["Microsoft.CognitiveServices", "Microsoft.App"]

  features {}
}
