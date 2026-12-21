terraform {
  # 1.11 or later: the PostgreSQL administrator password is an ephemeral, write-only value.
  required_version = "~> 1.12"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "5.6.0"
    }
  }
}

provider "azurerm" {
  features {
    key_vault {
      # Do not read or purge the deleted vault on destroy. The vault keeps purge protection (it cannot be purged anyway), and
      # reading deleted vaults needs a permission at subscription scope that a deployer limited to the resource group does not have.
      # A soft-deleted vault keeps its name reserved for 90 days: use a new name when you reinstall.
      purge_soft_delete_on_destroy = false
    }
  }
  subscription_id = var.subscription_id
  # Resource provider registrations are a one-time prerequisite of the subscription (deploy/README.md), not done by every apply.
  resource_provider_registrations = "none"
}
