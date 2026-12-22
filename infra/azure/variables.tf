variable "subscription_id" {
  description = "The PERSONAL subscription to deploy into. Deliberately has no default."
  type        = string
}

variable "location" {
  description = "Azure region; the policies reject every other region."
  type        = string
  default     = "westus3"
}

variable "deploy_model" {
  description = "Create the model deployment. Leave false on the first apply so the policies can take effect."
  type        = bool
  default     = false
}

variable "model_name" {
  description = "Foundry model, also used as the deployment name and the only model the policy allows."
  type        = string
  default     = "gpt-oss-120b"
}

variable "model_format" {
  description = "Publisher label Azure uses for the model, from `az cognitiveservices model list`."
  type        = string
  default     = "OpenAI-OSS"
}

variable "model_sku" {
  description = "Pay-per-token deployment type. New subscriptions may have quota for only one of these."
  type        = string
  default     = "GlobalStandard"

  validation {
    condition     = contains(["DataZoneStandard", "GlobalStandard"], var.model_sku)
    error_message = "Only pay-per-token types are allowed; provisioned types bill by the hour."
  }
}

variable "tokens_per_minute_thousands" {
  description = "Model rate limit in thousands of tokens per minute. This is the real cost brake."
  type        = number
  default     = 1

  validation {
    condition     = var.tokens_per_minute_thousands >= 1 && var.tokens_per_minute_thousands <= 5
    error_message = "Keep the limit between 1 and 5 (1,000 to 5,000 tokens per minute)."
  }
}

variable "deploy_container_app" {
  description = "Host the dispatcher on Azure Container Apps. Needs container_image to be published first."
  type        = bool
  default     = false
}

variable "container_image" {
  description = "Public image to run."
  type        = string
  default     = "ghcr.io/rawson08/the-llm-dispatcher:0.1.0"
}
