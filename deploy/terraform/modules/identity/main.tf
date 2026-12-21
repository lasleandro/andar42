# Two user-assigned identities:
#   app     runs both Web Apps: pulls the image (AcrPull) and resolves Key Vault references (Key Vault Secrets User).
#   deploy  the GitHub Actions deploy workflow, federated to exactly one GitHub environment of one repository:
#           no client secret and no publish profile exist. The subject pins it to that repository and environment.

resource "azurerm_user_assigned_identity" "app" {
  name                = "${var.name_prefix}-app"
  location            = var.location
  resource_group_name = var.resource_group_name
  tags                = var.tags
}

resource "azurerm_user_assigned_identity" "deploy" {
  name                = "${var.name_prefix}-deploy"
  location            = var.location
  resource_group_name = var.resource_group_name
  tags                = var.tags
}

resource "azurerm_federated_identity_credential" "deploy" {
  name                      = "${var.name_prefix}-deploy-github"
  user_assigned_identity_id = azurerm_user_assigned_identity.deploy.id
  audience                  = ["api://AzureADTokenExchange"]
  issuer                    = "https://token.actions.githubusercontent.com"
  subject                   = "repo:${var.github_repository}:environment:${var.github_environment}"
}
