variable "subscription_id" {
  type = string
}

variable "tenant_id" {
  type = string
}

variable "location" {
  description = "Azure region. Not decided yet (D-03 of the roadmap): no default on purpose."
  type        = string
}

variable "environment" {
  description = "dev, homologation or production. Each has its own state and tfvars."
  type        = string
  validation {
    condition     = contains(["dev", "homologation", "production"], var.environment)
    error_message = "environment must be dev, homologation or production."
  }
}

variable "name_prefix" {
  description = "Short prefix for resource names (lowercase letters, digits and hyphens, max 12), unique per environment."
  type        = string
  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{1,11}$", var.name_prefix))
    error_message = "name_prefix must start with a letter and use 2-12 lowercase letters, digits or hyphens."
  }
}

variable "tags" {
  type    = map(string)
  default = {}
}

variable "resource_group_name" {
  description = "Resource group created for this environment."
  type        = string
}

variable "github_repository" {
  description = "owner/name of the repository whose deploy workflow may deploy this environment (OIDC, no secret)."
  type        = string
}

# -- Network ----------------------------------------------------------------------------------------------
variable "network" {
  type = object({
    address_space                = optional(list(string), ["10.42.0.0/16"])
    app_subnet_cidr              = optional(string, "10.42.1.0/26")
    postgres_subnet_cidr         = optional(string, "10.42.2.0/28")
    private_endpoint_subnet_cidr = optional(string, "10.42.3.0/27")
    ops_subnet_cidr              = optional(string, "10.42.4.0/28")
  })
  default = {}
}

# -- Container image --------------------------------------------------------------------------------------
variable "container_registry" {
  description = "Existing Azure Container Registry the deploy workflow pushes to and the Web Apps pull from (managed identity, no admin user)."
  type = object({
    name                = string
    resource_group_name = string
  })
}

variable "image_repository" {
  type    = string
  default = "andar42"
}

variable "initial_image_tag" {
  description = "Tag of the first deployment only. Until the deploy workflow has pushed and deployed an image, the Web Apps cannot start."
  type        = string
  default     = "initial"
}

# -- App Service ------------------------------------------------------------------------------------------
variable "app_service_plan_sku" {
  description = "Plan SKU shared by the web app and the worker (B1 or higher)."
  type        = string
  default     = "P0v3"
}

variable "worker_enabled" {
  description = "Create the worker Web App (same plan, same image, APP_ROLE=worker, no public route): the flow worker."
  type        = bool
  default     = false
}

variable "alert_email" {
  description = "Kognita's address for the worker alerts (heartbeat stopped, timer overdue). Empty: no alerts."
  type        = string
  default     = ""
}

# -- Key Vault --------------------------------------------------------------------------------------------
variable "key_vault_name" {
  description = "Vault name (3-24 chars, globally unique). Empty: <name_prefix>-kv."
  type        = string
  default     = ""
}

variable "tenant_key_vault_name" {
  description = "Vault of the tenants' secrets (3-24 chars, globally unique). Empty: <name_prefix>-tkv."
  type        = string
  default     = ""
}

variable "key_vault_operator_ip_ranges" {
  description = "Public CIDRs allowed through the vault firewall while an operator writes secrets. Keep it empty otherwise."
  type        = list(string)
  default     = []
}

variable "key_vault_officer_principal_ids" {
  description = "Microsoft Entra object ids (users or groups) that write the vault's secrets (Key Vault Secrets Officer)."
  type        = map(string)
  default     = {}
}

# -- PostgreSQL -------------------------------------------------------------------------------------------
variable "postgres" {
  type = object({
    sku_name               = optional(string, "B_Standard_B1ms")
    storage_mb             = optional(number, 32768)
    version                = optional(string, "16")
    backup_retention_days  = optional(number, 7)
    geo_redundant_backup   = optional(bool, false)
    high_availability_mode = optional(string)
    database_name          = optional(string, "andar42db")
    administrator_login    = optional(string, "andar42admin")
    # Login role of the application, created by deploy/postgres/create_app_role.sql (NOSUPERUSER NOBYPASSRLS). Owns nothing.
    app_role = optional(string, "andar42_app")
    # Owner of the database and its tables; used only by the migrations at the web app's start.
    owner_role = optional(string, "andar42_owner")
  })
  default = {}
}

variable "postgres_admin_password" {
  description = "PostgreSQL administrator password. Write-only and ephemeral: give it (TF_VAR_postgres_admin_password) on the first apply and when rotating; it is never stored in the state."
  type        = string
  sensitive   = true
  ephemeral   = true
  default     = null
}

variable "postgres_admin_password_version" {
  description = "Increase together with a new postgres_admin_password to rotate it."
  type        = number
  default     = 1
}

variable "public_origin" {
  description = "The HTTPS origin people open (custom domain, or the web app's default host name), without a trailing slash. Sign-in returns here."
  type        = string
  validation {
    condition     = can(regex("^https://[a-z0-9.-]+(:[0-9]+)?$", var.public_origin))
    error_message = "public_origin must be https://host, without a path or a trailing slash."
  }
}

variable "google_client_id" {
  description = "Client id of the platform's Google OAuth client (not a secret). Empty: sign-in answers that it is not configured."
  type        = string
  default     = ""
}
