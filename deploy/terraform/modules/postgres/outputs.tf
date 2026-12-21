output "id" {
  value = azurerm_postgresql_flexible_server.this.id
}

output "fqdn" {
  description = "<name>.postgres.database.azure.com: the name in the server certificate, so sslmode=verify-full matches it."
  value       = azurerm_postgresql_flexible_server.this.fqdn
}

output "database_name" {
  value = azurerm_postgresql_flexible_server_database.app.name
}
