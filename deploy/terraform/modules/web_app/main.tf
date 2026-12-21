# A Linux container Web App running the Andar 42 image. The same module builds the web app (public) and the worker
# (public_inbound = false: every inbound request is denied, on the site and on its SCM site; the platform's Health check
# is sent internally and still reaches it).
#
# TLS: HTTPS only, minimum inbound TLS 1.3 on the site and on the SCM site. App Service terminates TLS in front of the
# container; the container listens on plain HTTP on WEBSITES_PORT.
# Outbound: all traffic goes through the VNet (Key Vault references to a private vault need it on Linux), and leaves to the
# internet through the environment's NAT gateway.
# The image tag is set by the deploy workflow after the first apply, so later plans leave it alone.

resource "azurerm_linux_web_app" "this" {
  name                      = var.name
  resource_group_name       = var.resource_group_name
  location                  = var.location
  service_plan_id           = var.service_plan_id
  https_only                = true
  client_affinity_enabled   = false
  virtual_network_subnet_id = var.subnet_id
  tags                      = var.tags
  app_settings = merge(var.app_settings, {
    WEBSITES_PORT                       = "8000"
    WEBSITES_ENABLE_APP_SERVICE_STORAGE = "false"
  })

  # Deployments sign in with Microsoft Entra (the deploy identity); no basic-auth publishing credential exists.
  ftp_publish_basic_authentication_enabled       = false
  webdeploy_publish_basic_authentication_enabled = false

  identity {
    type         = "UserAssigned"
    identity_ids = [var.identity.id]
  }
  key_vault_reference_identity_id = var.identity.id

  site_config {
    always_on                                     = true
    http2_enabled                                 = true
    ftps_state                                    = "Disabled"
    minimum_tls_version                           = "1.3"
    scm_minimum_tls_version                       = "1.3"
    health_check_path                             = var.health_check_path
    health_check_eviction_time_in_min             = 10
    vnet_route_all_enabled                        = true
    container_registry_use_managed_identity       = true
    container_registry_managed_identity_client_id = var.identity.client_id
    ip_restriction_default_action                 = var.public_inbound ? "Allow" : "Deny"
    scm_ip_restriction_default_action             = var.public_inbound ? "Allow" : "Deny"

    application_stack {
      docker_registry_url = "https://${var.registry_login_server}"
      docker_image_name   = var.image
    }
  }

  lifecycle {
    ignore_changes = [site_config[0].application_stack[0].docker_image_name]
  }
}
