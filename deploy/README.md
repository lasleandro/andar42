# Andar 42 on Azure

OpenTofu stack (`terraform/`), container entrypoint (`startup.sh`) and the database bootstrap (`postgres/`). The image is
built from the root `Dockerfile` and deployed by `.github/workflows/deploy-azure.yml`. Ported from Kirya Core
(revision `e0b3e487`, `deploy/terraform`), stripped to App Service.

One environment per state: `dev`, `homologation`, `production`. Only homologation is targeted in FC0.

| Piece | What it is |
| --- | --- |
| App Service plan (Linux) | Shared by the web app and the worker app. |
| Web app `<prefix>-web` | API plus the built SPA. `APP_ROLE=web`. Health check `/health/ready`. Inbound TLS 1.3 minimum. |
| Worker app `<prefix>-worker` | Only with `worker_enabled = true` (FC3). Same image, `APP_ROLE=worker`, Always On, every inbound request denied, health check `/health/live`. |
| PostgreSQL Flexible Server 16 | Private access (delegated subnet), database `andar42db`, `require_secure_transport=on`, `ssl_min_protocol_version=TLSv1.3`. |
| Key Vault | RBAC, soft delete 90 days, purge protection, private endpoint. Holds `pg-app-password` and `pg-owner-password`. |
| Identities | `<prefix>-app` (image pull, Key Vault references) and `<prefix>-deploy` (GitHub OIDC, one environment). |
| Network | VNet, NAT gateway with one static egress address, private DNS for PostgreSQL and Key Vault, an `ops` subnet for one-shot containers. |

## First deployment of an environment

1. **Subscription prerequisites** (once per subscription). Register the resource providers `Microsoft.Web`,
   `Microsoft.DBforPostgreSQL`, `Microsoft.KeyVault`, `Microsoft.Network`, `Microsoft.ManagedIdentity` and
   `Microsoft.ContainerInstance` (the stack does not register them). Create the state Storage Account and container of
   `terraform/environments/<env>.backend.hcl.example`, with shared key access disabled. The person or pipeline that runs
   OpenTofu needs Owner (or Contributor plus User Access Administrator) on the subscription and on the container
   registry, because the stack creates role assignments there, and Storage Blob Data Contributor on the state container.
2. **Values.** Copy `terraform/environments/<env>.tfvars.example` and `<env>.backend.hcl.example` without the
   `.example` suffix and fill them in. Do not commit the copies. `location` is required and has no default (D-03).
3. **Apply.** From `deploy/terraform`, with a new administrator password from your password manager:

   ```bash
   tofu init -backend-config=environments/homologation.backend.hcl
   export TF_VAR_postgres_admin_password='...'   # write-only: never stored in the state
   tofu apply -var-file=environments/homologation.tfvars
   ```

   The Web Apps cannot start until the first image is deployed (step 6); that is expected.
4. **Secrets in Key Vault.** Generate a password for the application role and one for the owner role. Add your Entra object id to
   `key_vault_officer_principal_ids` and your public address (`x.x.x.x/32`) to `key_vault_operator_ip_ranges`,
   apply, then write the secret and close the firewall again (empty list, apply):

   ```bash
   az keyvault secret set --vault-name "$(tofu output -raw key_vault_name)" --name pg-app-password --file app-password.txt
   az keyvault secret set --vault-name "$(tofu output -raw key_vault_name)" --name pg-owner-password --file owner-password.txt
   ```

   In the same window, write the sign-in secrets: the session secret, the envelope's master key (32 random bytes,
   base64url) and the secret of the Google OAuth client whose id is `google_client_id`. The apps refuse to start
   while any of them is missing.

   ```bash
   python -c "import secrets;print(secrets.token_urlsafe(48), end='')" > jwt-secret.txt
   python -c "import secrets,base64;print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode(), end='')" > encryption-key.txt
   az keyvault secret set --vault-name "$(tofu output -raw key_vault_name)" --name jwt-secret-key --file jwt-secret.txt
   az keyvault secret set --vault-name "$(tofu output -raw key_vault_name)" --name encryption-key --file encryption-key.txt
   az keyvault secret set --vault-name "$(tofu output -raw key_vault_name)" --name google-client-secret --file google-client-secret.txt
   ```

   The second vault (`tenant_key_vault_name` output) holds the tenants' own secrets, written by the app; it needs no
   operator step. Delete the files afterwards. The encryption key cannot be changed by replacing the secret: what it sealed would
   no longer open (rotation comes with the secret store keyring).

5. **Owner and application roles in PostgreSQL** (`postgres/create_app_role.sql`). The server has no public endpoint, so a one-shot
   container runs `psql` inside the VNet, in the `ops` subnet. Passwords travel as secure environment variables, never on
   the command line:

   ```bash
   az container create --resource-group "$(tofu output -raw resource_group_name)" --name andar42-db-bootstrap \
     --image postgres:16 --os-type Linux --cpu 1 --memory 1 --restart-policy Never \
     --subnet "$(tofu output -raw ops_subnet_id)" \
     --environment-variables PGHOST="$(tofu output -raw postgres_fqdn)" PGUSER=andar42admin PGDATABASE=postgres \
       PGSSLMODE=verify-full PGSSLROOTCERT=/etc/ssl/certs/ca-certificates.crt \
       ANDAR42_OWNER_ROLE=andar42_owner ANDAR42_APP_ROLE=andar42_app ANDAR42_DATABASE=andar42db \
       BOOTSTRAP_SQL="$(cat ../postgres/create_app_role.sql)" \
     --secure-environment-variables PGPASSWORD="$TF_VAR_postgres_admin_password" ANDAR42_APP_PASSWORD="$(cat app-password.txt)" \
       ANDAR42_OWNER_PASSWORD="$(cat owner-password.txt)" \
     --command-line "bash -c 'apt-get update -qq && apt-get install -y -qq --no-install-recommends ca-certificates >/dev/null && printenv BOOTSTRAP_SQL | psql -f -'"
   az container logs --resource-group "$(tofu output -raw resource_group_name)" --name andar42-db-bootstrap
   az container delete --resource-group "$(tofu output -raw resource_group_name)" --name andar42-db-bootstrap --yes
   ```

   The log ends with two rows, `andar42_app | f | f | f | f` and `andar42_owner | f | f | f | f` (not superuser, no
   BYPASSRLS, no CREATEROLE, no CREATEDB). Delete the local password files afterwards.
6. **GitHub.** Create the GitHub environment named like the OpenTofu environment (`homologation`) and add the variables
   of `tofu output github_environment_variables`. Run the `Deploy to Azure Web App` workflow on the ref to deploy. It
   waits until `/health/ready` answers 200.

## Settings

The apps read the variables of `.env.example` from their App Service settings, written by the stack (`main.tf`,
`local.common_settings`). `PG_LOCAL_PASSWORD` is a Key Vault reference resolved by the app identity. `ENVIRONMENT` is
`staging` outside production, so `/docs` is off and an `sslmode` below `verify-full` is refused. The image sets
`PGSSLROOTCERT=/etc/ssl/certs/ca-certificates.crt`: psycopg-binary bundles its own OpenSSL, whose default trust paths
do not exist in the image, and without it `sslmode=verify-full` cannot verify the server.
