variable "name" {
  description = "Web App name (globally unique host name prefix)."
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9-]{0,58}[a-z0-9]$", var.name))
    error_message = "The web app name must be 2-60 lowercase letters, digits or hyphens."
  }
}

variable "resource_group_name" {
  type = string
}

variable "location" {
  type = string
}

variable "service_plan_id" {
  type = string
}

variable "subnet_id" {
  description = "Subnet delegated to Microsoft.Web/serverFarms (VNet integration)."
  type        = string
}

variable "identity" {
  description = "User-assigned identity that pulls the image and resolves Key Vault references."
  type = object({
    id        = string
    client_id = string
  })
}

variable "registry_login_server" {
  type = string
}

variable "image" {
  description = "repository:tag of the first deployment. Later deployments set it from the workflow."
  type        = string
}

variable "health_check_path" {
  type = string
}

variable "public_inbound" {
  description = "false denies every inbound request (site and SCM): the worker has no public route."
  type        = bool
}

variable "app_settings" {
  description = "Application settings. Secrets are Key Vault references, never values."
  type        = map(string)
  default     = {}
}

variable "tags" {
  type    = map(string)
  default = {}
}
