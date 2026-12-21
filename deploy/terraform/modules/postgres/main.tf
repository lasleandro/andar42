# Private-access PostgreSQL Flexible Server (VNet integration, no public endpoint), password authentication.
# Two roles, never the same one:
#   administrator  created here; member of azure_pg_admin (NOSUPERUSER, CREATEDB, CREATEROLE). Used once, to run
#                  deploy/postgres/create_app_role.sql. Its password is write-only: it never enters the state.
#   app role       created by that script: NOSUPERUSER NOBYPASSRLS. It owns the schema it migrates, and the tables use
#                  FORCE ROW LEVEL SECURITY, so the policies apply to it as owner. Its password lives in Key Vault only.
# Only TLS 1.3 is accepted.

resource "azurerm_postgresql_flexible_server" "this" {
  name                              = var.name
  location                          = var.location
  resource_group_name               = var.resource_group_name
  version                           = var.postgres_version
  sku_name                          = var.sku_name
  storage_mb                        = var.storage_mb
  backup_retention_days             = var.backup_retention_days
  geo_redundant_backup_enabled      = var.geo_redundant_backup
  delegated_subnet_id               = var.delegated_subnet_id
  private_dns_zone_id               = var.private_dns_zone_id
  public_network_access_enabled     = false
  administrator_login               = var.administrator_login
  administrator_password_wo         = var.administrator_password
  administrator_password_wo_version = var.administrator_password_version
  tags                              = var.tags

  authentication {
    active_directory_auth_enabled = false
    password_auth_enabled         = true
  }

  dynamic "high_availability" {
    for_each = var.high_availability_mode == null ? [] : [1]
    content {
      mode = var.high_availability_mode
    }
  }

  lifecycle {
    ignore_changes = [zone, high_availability[0].standby_availability_zone]
  }
}

resource "azurerm_postgresql_flexible_server_configuration" "require_tls" {
  name      = "require_secure_transport"
  server_id = azurerm_postgresql_flexible_server.this.id
  value     = "on"
}

resource "azurerm_postgresql_flexible_server_configuration" "min_tls" {
  name      = "ssl_min_protocol_version"
  server_id = azurerm_postgresql_flexible_server.this.id
  value     = "TLSv1.3"
}

resource "azurerm_postgresql_flexible_server_database" "app" {
  name      = var.database_name
  server_id = azurerm_postgresql_flexible_server.this.id
  charset   = "UTF8"
  collation = "en_US.utf8"
}
