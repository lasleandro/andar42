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

variable "address_space" {
  type = list(string)
}

variable "app_subnet_cidr" {
  description = "Web App VNet integration. One plan uses one subnet; /26 leaves room to scale out."
  type        = string
}

variable "postgres_subnet_cidr" {
  type = string
}

variable "private_endpoint_subnet_cidr" {
  type = string
}

variable "ops_subnet_cidr" {
  type = string
}
