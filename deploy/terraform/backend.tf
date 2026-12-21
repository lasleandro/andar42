# State lives in an Azure Storage Account, authenticated with Microsoft Entra (no access keys). One state per environment:
# the rest of the settings come from environments/<environment>.backend.hcl (copy the .example), for example
#   tofu init -backend-config=environments/homologation.backend.hcl
terraform {
  backend "azurerm" {
    use_azuread_auth = true
  }
}
