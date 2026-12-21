variable "name" {
  description = "App Service plan name."
  type        = string

  validation {
    condition     = can(regex("^[a-zA-Z0-9-]{1,60}$", var.name))
    error_message = "The plan name must be 1-60 letters, digits or hyphens."
  }
}

variable "resource_group_name" {
  type = string
}

variable "location" {
  type = string
}

variable "sku_name" {
  description = "App Service plan SKU (B1 or higher: VNet integration and Always On)."
  type        = string
}

variable "tags" {
  type    = map(string)
  default = {}
}
