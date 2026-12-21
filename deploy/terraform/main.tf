# Andar 42 on Azure, one environment per state: a VNet, a private PostgreSQL Flexible Server, a private Key Vault and one
# App Service plan with the web app (API plus the built SPA) and, when worker_enabled, the worker app. Both apps run the
# same image; APP_ROLE tells them apart (deploy/startup.sh).

locals {
  tags       = merge({ application = "andar42", environment = var.environment, managed-by = "opentofu" }, var.tags)
  vault_name = var.key_vault_name != "" ? var.key_vault_name : "${var.name_prefix}-kv"
  # Tenant secrets (BYOK keys) in a vault of their own: the app writes there, and only reads the platform vault above.
  tenant_vault_name = var.tenant_key_vault_name != "" ? var.tenant_key_vault_name : "${var.name_prefix}-tkv"
  postgres_name     = "${var.name_prefix}-pg"
  image             = "${var.image_repository}:${var.initial_image_tag}"

  # The secrets the operator writes once (deploy/README.md); the apps read them through Key Vault references.
  pg_password_secret       = "pg-app-password"
  pg_owner_password_secret = "pg-owner-password"
  jwt_secret               = "jwt-secret-key"
  encryption_key_secret    = "encryption-key"
  google_secret            = "google-client-secret"

  # Read by backend/app/config.py. ENVIRONMENT is strict outside development: sslmode below verify-full is refused there.
  common_settings = {
    ENVIRONMENT            = var.environment == "production" ? "production" : "staging"
    HSTS_ENABLED           = "true"
    CORS_ORIGINS           = "" # the SPA is served by the same origin as the API
    PG_LOCAL_HOST          = module.postgres.fqdn
    PG_LOCAL_PORT          = "5432"
    PG_LOCAL_USER          = var.postgres.app_role
    PG_LOCAL_PASSWORD      = "@Microsoft.KeyVault(VaultName=${module.keyvault.name};SecretName=${local.pg_password_secret})"
    ANDAR42_LOCAL_DATABASE = module.postgres.database_name
    PG_SSLMODE             = "verify-full"
    OTEL_ENABLED           = "false"
    # Sign-in. An unresolved Key Vault reference stops startup (config.py), so a missing secret cannot weaken it.
    FRONTEND_URL         = var.public_origin
    COOKIE_SECURE        = "true"
    JWT_SECRET_KEY       = "@Microsoft.KeyVault(VaultName=${module.keyvault.name};SecretName=${local.jwt_secret})"
    ENCRYPTION_KEY       = "@Microsoft.KeyVault(VaultName=${module.keyvault.name};SecretName=${local.encryption_key_secret})"
    GOOGLE_CLIENT_ID     = var.google_client_id
    GOOGLE_CLIENT_SECRET = "@Microsoft.KeyVault(VaultName=${module.keyvault.name};SecretName=${local.google_secret})"
    GOOGLE_REDIRECT_URL  = "${var.public_origin}/api/v1/auth/google/callback"
    # The MCP server for the customer's AI assistant: off until the assistant is chosen at installation (FC7).
    MCP_ENABLED     = "false"
    PUBLIC_BASE_URL = var.public_origin
    # Tenant secrets (backend/app/services/connector_secrets.py), through the app's managed identity.
    SECRET_STORE_PROVIDER                      = "azure_key_vault"
    AZURE_KEY_VAULT_URI                        = module.tenant_keyvault.uri
    AZURE_KEY_VAULT_MANAGED_IDENTITY_CLIENT_ID = module.identity.app.client_id
  }
}

resource "azurerm_resource_group" "this" {
  name     = var.resource_group_name
  location = var.location
  tags     = local.tags
}

data "azurerm_container_registry" "this" {
  name                = var.container_registry.name
  resource_group_name = var.container_registry.resource_group_name
}

module "network" {
  source                       = "./modules/network"
  name_prefix                  = var.name_prefix
  location                     = var.location
  resource_group_name          = azurerm_resource_group.this.name
  tags                         = local.tags
  address_space                = var.network.address_space
  app_subnet_cidr              = var.network.app_subnet_cidr
  postgres_subnet_cidr         = var.network.postgres_subnet_cidr
  private_endpoint_subnet_cidr = var.network.private_endpoint_subnet_cidr
  ops_subnet_cidr              = var.network.ops_subnet_cidr
}

module "identity" {
  source              = "./modules/identity"
  name_prefix         = var.name_prefix
  location            = var.location
  resource_group_name = azurerm_resource_group.this.name
  tags                = local.tags
  github_repository   = var.github_repository
  github_environment  = var.environment
}

module "keyvault" {
  source                        = "./modules/keyvault"
  name                          = local.vault_name
  location                      = var.location
  resource_group_name           = azurerm_resource_group.this.name
  tenant_id                     = var.tenant_id
  tags                          = local.tags
  private_endpoint_subnet_id    = module.network.private_endpoint_subnet_id
  private_dns_zone_id           = module.network.keyvault_private_dns_zone_id
  operator_ip_ranges            = var.key_vault_operator_ip_ranges
  secrets_user_principal_ids    = { app = module.identity.app.principal_id }
  secrets_officer_principal_ids = var.key_vault_officer_principal_ids
}

module "tenant_keyvault" {
  source                        = "./modules/keyvault"
  name                          = local.tenant_vault_name
  location                      = var.location
  resource_group_name           = azurerm_resource_group.this.name
  tenant_id                     = var.tenant_id
  tags                          = local.tags
  private_endpoint_subnet_id    = module.network.private_endpoint_subnet_id
  private_dns_zone_id           = module.network.keyvault_private_dns_zone_id
  operator_ip_ranges            = []
  secrets_user_principal_ids    = {}
  secrets_officer_principal_ids = { app = module.identity.app.principal_id }
}

module "postgres" {
  source                         = "./modules/postgres"
  name                           = local.postgres_name
  location                       = var.location
  resource_group_name            = azurerm_resource_group.this.name
  tags                           = local.tags
  delegated_subnet_id            = module.network.postgres_subnet_id
  private_dns_zone_id            = module.network.postgres_private_dns_zone_id
  postgres_version               = var.postgres.version
  sku_name                       = var.postgres.sku_name
  storage_mb                     = var.postgres.storage_mb
  backup_retention_days          = var.postgres.backup_retention_days
  geo_redundant_backup           = var.postgres.geo_redundant_backup
  high_availability_mode         = var.postgres.high_availability_mode
  database_name                  = var.postgres.database_name
  administrator_login            = var.postgres.administrator_login
  administrator_password         = var.postgres_admin_password
  administrator_password_version = var.postgres_admin_password_version
}

module "plan" {
  source              = "./modules/app_service_plan"
  name                = "${var.name_prefix}-plan"
  resource_group_name = azurerm_resource_group.this.name
  location            = var.location
  sku_name            = var.app_service_plan_sku
  tags                = local.tags
}

module "web" {
  source                = "./modules/web_app"
  name                  = "${var.name_prefix}-web"
  resource_group_name   = azurerm_resource_group.this.name
  location              = var.location
  service_plan_id       = module.plan.id
  subnet_id             = module.network.app_subnet_id
  identity              = module.identity.app
  registry_login_server = data.azurerm_container_registry.this.login_server
  image                 = local.image
  # 503 until the database answers and the schema is current: the platform keeps traffic off such an instance.
  health_check_path = "/health/ready"
  public_inbound    = true
  # Only the web app migrates (deploy/startup.sh), so only it holds the owner role's credentials.
  app_settings = merge(local.common_settings, {
    APP_ROLE              = "web"
    PG_MIGRATION_USER     = var.postgres.owner_role
    PG_MIGRATION_PASSWORD = "@Microsoft.KeyVault(VaultName=${module.keyvault.name};SecretName=${local.pg_owner_password_secret})"
  })
  tags = local.tags

  depends_on = [azurerm_role_assignment.app_pulls_images]
}

# Background workers (D-22): Always On, no public route, health check on liveness. deploy/startup.sh starts the flow
# worker (backend/app/worker_app.py) on APP_ROLE=worker.
module "worker" {
  count                 = var.worker_enabled ? 1 : 0
  source                = "./modules/web_app"
  name                  = "${var.name_prefix}-worker"
  resource_group_name   = azurerm_resource_group.this.name
  location              = var.location
  service_plan_id       = module.plan.id
  subnet_id             = module.network.app_subnet_id
  identity              = module.identity.app
  registry_login_server = data.azurerm_container_registry.this.login_server
  image                 = local.image
  health_check_path     = "/health/live"
  public_inbound        = false
  app_settings          = merge(local.common_settings, { APP_ROLE = "worker" })
  tags                  = local.tags

  depends_on = [azurerm_role_assignment.app_pulls_images]
}

# -- Worker alerts (roadmap §4.5) --------------------------------------------------------------------------
# A timer that does not fire raises no error: the deadline just passes. The worker logs a heartbeat line once a minute
# with the queue's lag (backend/app/flow_worker.py); its console logs go to Log Analytics, where two rules read them.
locals {
  worker_alerts = var.worker_enabled && var.alert_email != ""
}

resource "azurerm_log_analytics_workspace" "this" {
  count               = local.worker_alerts ? 1 : 0
  name                = "${var.name_prefix}-logs"
  resource_group_name = azurerm_resource_group.this.name
  location            = var.location
  sku                 = "PerGB2018"
  retention_in_days   = 30
  tags                = local.tags
}

resource "azurerm_monitor_diagnostic_setting" "worker_logs" {
  count                      = local.worker_alerts ? 1 : 0
  name                       = "worker-console-logs"
  target_resource_id         = module.worker[0].id
  log_analytics_workspace_id = azurerm_log_analytics_workspace.this[0].id

  enabled_log {
    category = "AppServiceConsoleLogs"
  }
}

resource "azurerm_monitor_action_group" "kognita" {
  count               = local.worker_alerts ? 1 : 0
  name                = "${var.name_prefix}-kognita"
  resource_group_name = azurerm_resource_group.this.name
  short_name          = "kognita"
  tags                = local.tags

  email_receiver {
    name          = "kognita"
    email_address = var.alert_email
  }
}

# No heartbeat line in five minutes: the worker is stopped or cannot reach the database. Checked every five minutes, so
# the alert reaches Kognita within about ten minutes of the stop.
resource "azurerm_monitor_scheduled_query_rules_alert_v2" "worker_heartbeat_stopped" {
  count                = local.worker_alerts ? 1 : 0
  name                 = "${var.name_prefix}-worker-heartbeat-stopped"
  resource_group_name  = azurerm_resource_group.this.name
  location             = var.location
  scopes               = [azurerm_log_analytics_workspace.this[0].id]
  description          = "The flow worker logged no heartbeat in five minutes: timers and decisions are not being processed."
  severity             = 1
  evaluation_frequency = "PT5M"
  window_duration      = "PT5M"
  tags                 = local.tags

  criteria {
    query                   = "AppServiceConsoleLogs | where ResultDescription has 'flow_worker.heartbeat'"
    time_aggregation_method = "Count"
    operator                = "LessThan"
    threshold               = 1
  }

  action {
    action_groups = [azurerm_monitor_action_group.kognita[0].id]
  }

  depends_on = [azurerm_monitor_diagnostic_setting.worker_logs]
}

# A due timer not fired for five minutes: the worker runs but falls behind (or fails on one run in a loop).
resource "azurerm_monitor_scheduled_query_rules_alert_v2" "timer_overdue" {
  count                = local.worker_alerts ? 1 : 0
  name                 = "${var.name_prefix}-timer-overdue"
  resource_group_name  = azurerm_resource_group.this.name
  location             = var.location
  scopes               = [azurerm_log_analytics_workspace.this[0].id]
  description          = "A flow timer is more than five minutes overdue."
  severity             = 2
  evaluation_frequency = "PT5M"
  window_duration      = "PT5M"
  tags                 = local.tags

  criteria {
    query                   = <<-KQL
      AppServiceConsoleLogs
      | where ResultDescription has 'flow_worker.heartbeat'
      | extend timer_lag_seconds = toreal(extract(@"timer_lag_seconds=(\d+)", 1, ResultDescription))
      | where timer_lag_seconds > 300
    KQL
    time_aggregation_method = "Count"
    operator                = "GreaterThan"
    threshold               = 0
  }

  action {
    action_groups = [azurerm_monitor_action_group.kognita[0].id]
  }

  depends_on = [azurerm_monitor_diagnostic_setting.worker_logs]
}

# -- Role assignments outside the vault -------------------------------------------------------------------
resource "azurerm_role_assignment" "app_pulls_images" {
  scope                = data.azurerm_container_registry.this.id
  role_definition_name = "AcrPull"
  principal_id         = module.identity.app.principal_id
}

resource "azurerm_role_assignment" "deploy_pushes_images" {
  scope                = data.azurerm_container_registry.this.id
  role_definition_name = "AcrPush"
  principal_id         = module.identity.deploy.principal_id
}

resource "azurerm_role_assignment" "deploy_updates_web" {
  scope                = module.web.id
  role_definition_name = "Website Contributor"
  principal_id         = module.identity.deploy.principal_id
}

resource "azurerm_role_assignment" "deploy_updates_worker" {
  count                = var.worker_enabled ? 1 : 0
  scope                = module.worker[0].id
  role_definition_name = "Website Contributor"
  principal_id         = module.identity.deploy.principal_id
}
