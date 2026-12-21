variable "name_prefix" {
  type = string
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

variable "github_repository" {
  description = "owner/name of the repository whose deploy workflow may sign in as the deploy identity."
  type        = string
}

variable "github_environment" {
  description = "GitHub environment of that workflow (the federated credential's subject)."
  type        = string
}
