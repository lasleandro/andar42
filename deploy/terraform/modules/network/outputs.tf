output "vnet_id" {
  value = azurerm_virtual_network.this.id
}

output "app_subnet_id" {
  # The Web App joins the subnet only once its outbound path exists: the NAT gateway carries the image pull and every call out.
  value      = azurerm_subnet.app.id
  depends_on = [azurerm_subnet_nat_gateway_association.app, azurerm_nat_gateway_public_ip_association.this]
}

output "postgres_subnet_id" {
  value = azurerm_subnet.postgres.id
}

output "private_endpoint_subnet_id" {
  value = azurerm_subnet.private_endpoints.id
}

output "ops_subnet_id" {
  value = azurerm_subnet.ops.id
}

output "postgres_private_dns_zone_id" {
  value = azurerm_private_dns_zone.this["postgres"].id
  # The flexible server is created in the zone: the zone must already be linked to the VNet, or the first apply races.
  depends_on = [azurerm_private_dns_zone_virtual_network_link.this]
}

output "keyvault_private_dns_zone_id" {
  value = azurerm_private_dns_zone.this["keyvault"].id
}

output "egress_ip" {
  description = "Static address of every outbound call of the Web Apps (Google, Gemini): give it to anyone who allowlists Andar 42."
  value       = azurerm_public_ip.egress.ip_address
}
