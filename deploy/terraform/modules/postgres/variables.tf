variable "name" {
  description = "Flexible Server name (globally unique)."
  type        = string
}

variable "location" {
  type = string
}

variable "resource_group_name" {
  type = string
}

variable "tags" {
  type    = map(string)
  default = {}
}

variable "delegated_subnet_id" {
  description = "Subnet delegated to Microsoft.DBforPostgreSQL/flexibleServers (private access, no public endpoint)."
  type        = string
}

variable "private_dns_zone_id" {
  type = string
}

variable "postgres_version" {
  type = string
}

variable "sku_name" {
  type = string
}

variable "storage_mb" {
  type = number
}

variable "backup_retention_days" {
  type = number
}

variable "geo_redundant_backup" {
  type = bool
}

variable "high_availability_mode" {
  description = "null (none) or ZoneRedundant / SameZone."
  type        = string
  default     = null
}

variable "database_name" {
  type = string
}

variable "administrator_login" {
  type = string
}

variable "administrator_password" {
  description = "Write-only: sent to Azure, never stored in the state or the plan."
  type        = string
  sensitive   = true
  ephemeral   = true
}

variable "administrator_password_version" {
  description = "Increase to send a new administrator_password (rotation)."
  type        = number
}
