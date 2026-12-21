# One Linux plan per environment. Both Web Apps (web and, from FC3, worker) share its machines; each keeps its own
# restart, logs and instance count. VNet integration and Always On need Basic or higher.

resource "azurerm_service_plan" "this" {
  name                = var.name
  resource_group_name = var.resource_group_name
  location            = var.location
  os_type             = "Linux"
  sku_name            = var.sku_name
  tags                = var.tags
}
