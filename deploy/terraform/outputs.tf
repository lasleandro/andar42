output "resource_group_name" {
  value = azurerm_resource_group.this.name
}

output "web_app_name" {
  value = module.web.name
}

output "web_app_url" {
  value = "https://${module.web.default_hostname}"
}

output "worker_app_name" {
  description = "Null while worker_enabled is false."
  value       = var.worker_enabled ? module.worker[0].name : null
}

output "postgres_fqdn" {
  value = module.postgres.fqdn
}

output "postgres_database_name" {
  value = module.postgres.database_name
}

output "key_vault_name" {
  value = module.keyvault.name
}

output "pg_password_secret_name" {
  description = "Key Vault secret the operator writes once with the application role's password."
  value       = local.pg_password_secret
}

output "egress_ip" {
  value = module.network.egress_ip
}

output "ops_subnet_id" {
  description = "Where the one-shot bootstrap container runs (deploy/README.md)."
  value       = module.network.ops_subnet_id
}

# Values for the GitHub environment of the deploy workflow (variables, not secrets: none of them grants anything alone).
output "github_environment_variables" {
  value = {
    AZURE_CLIENT_ID       = module.identity.deploy.client_id
    AZURE_TENANT_ID       = var.tenant_id
    AZURE_SUBSCRIPTION_ID = var.subscription_id
    AZURE_REGISTRY_NAME   = data.azurerm_container_registry.this.name
    AZURE_WEBAPP_NAME     = module.web.name
    AZURE_WORKER_APP_NAME = var.worker_enabled ? module.worker[0].name : ""
    AZURE_WEBAPP_URL      = module.web.default_hostname
  }
}

output "tenant_key_vault_name" {
  value = module.tenant_keyvault.name
}
