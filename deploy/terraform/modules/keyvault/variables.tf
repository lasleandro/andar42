variable "name" {
  description = "Vault name (3-24 chars, globally unique)."
  type        = string
}

variable "location" {
  type = string
}

variable "resource_group_name" {
  type = string
}

variable "tenant_id" {
  type = string
}

variable "tags" {
  type    = map(string)
  default = {}
}

variable "private_endpoint_subnet_id" {
  type = string
}

variable "private_dns_zone_id" {
  type = string
}

variable "operator_ip_ranges" {
  description = "Public addresses (CIDR) allowed through the vault firewall. Empty closes the public endpoint."
  type        = list(string)
  default     = []
}

variable "secrets_user_principal_ids" {
  description = "Principals that read secrets (Key Vault Secrets User)."
  type        = map(string)
  default     = {}
}

variable "secrets_officer_principal_ids" {
  description = "Principals that also write and delete secrets (Key Vault Secrets Officer): the operators who set them."
  type        = map(string)
  default     = {}
}
