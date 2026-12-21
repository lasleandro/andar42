# Cryptographic inventory

**Date:** 2026-12-21 (first version, phase FC0)
**Owner:** engineering. Updated in the same commit as any change that touches cryptography or adds a network link.

Andar 42 adopts a post-quantum posture from its first commit: hybrid key exchange (`X25519MLKEM768`) in TLS
wherever the other end offers it, AES-256-GCM for stored secrets, and no classical public-key signature under the
product's control. The reasons and limits are in the project document, section "Criptografia pós-quântica desde o
início", and in §4.4 of the [founder-customer roadmap](ROADMAPS/ROADMAP_FOUNDER_CUSTOMER_OFICIOS_2026-12-21.md).
This file is the record: what is used where, and what each link was measured to negotiate, with the date.

## Rules

Restated from Kirya Core's post-quantum work (finished 2026-12-14). Kirya's guide `CRYPTOGRAPHY-PQC.md` was not
found on disk; these rules were read from Kirya's roadmap and code.

1. Only `backend/app/core/crypto` imports a cryptography library. Enforced by `tests/test_crypto_boundary.py`.
2. Algorithms, versions and sizes are written only in `backend/app/core/crypto/config.py`.
3. Every encrypted value is a versioned envelope (`version:kid:nonce:ciphertext`). Reads accept every listed
   version; writes use the current one, so changing algorithm never needs downtime.
4. The data key is derived per purpose (HKDF-SHA-256), and tenant data always carries the tenant in the
   authenticated context (`crypto.tenant`). A value copied to another tenant, row or purpose does not decrypt.
5. Symmetric keys are 256 bits; a key of any other length is refused when loaded.
6. PyJWT with algorithms always named. No `python-jose`, no Fernet, no SHA-1.
7. Opaque tokens are stored as digests and compared in constant time.
8. No secret in browser storage.
9. OpenSSL 3.5 or later for the interpreter and the database driver, in development, CI and the runtime image.
   Checked by `scripts/check_runtime_tls_stack.py`.
10. This inventory changes in the same commit as the code.

## Uses of cryptography

| Use | Where | Algorithm | Quantum exposure | Notes |
| --- | --- | --- | --- | --- |
| Encrypted fields (credentials, tokens of the tenant) | `core/crypto/envelope.py`, `tenant.py` | AES-256-GCM, key from HKDF-SHA-256 | Resists (256-bit symmetric) | No encrypted database field exists yet. |
| Local secret store (development only) | `services/connector_secrets.py` through `core/crypto/envelope.py` | AES-256-GCM, purpose `secret.store` | Resists | One sealed file, `.secrets/` (ignored by git and the image). Outside development the settings require Azure Key Vault. |
| Tenant secrets on Azure (BYOK keys) | Key Vault `<prefix>-tkv` | Key Vault's own encryption at rest | Resists (AES-256) | A vault apart from the platform's: the app may write it, and only reads the platform vault. |
| Google sign-in flow cookie (state, nonce, PKCE verifier) | `services/google_signin.py` through `core/crypto/envelope.py` | AES-256-GCM, purpose `google.flow` | Resists | Lives at most 10 minutes. The key is `ENCRYPTION_KEY` (`services/app_keyring.py`), a Key Vault reference on Azure, until the secret store keyring replaces it. |
| Master keys | `core/crypto/keyring.py` | 256-bit secrets in Azure Key Vault | Resists | Key Vault has no ML-KEM or ML-DSA key types; none is needed. |
| Session tokens issued by Andar 42 | `services/sessions.py` through `core/crypto/jwk.py` | HS256, secret of at least 32 bytes | Resists | Only `HS256` may be signed (`SIGNING_JWS_ALGORITHMS`). Settings refuse a shorter secret outside development. Every token names its key (`kid`) so the secret can be rotated. |
| Google ID tokens | `services/google_signin.py`, `federated_jwks.py`, through `core/crypto/jwk.py` (verify) | RS256, Google's | Classical, owned by Google | Accepted list in `FEDERATED_ID_TOKEN_ALGORITHMS`. Keys fetched from Google's fixed key URL over TLS (measured above). The nonce is sent as a SHA-256 digest. |
| Pub/Sub push tokens (Gmail notifications) | `services/pubsub_push.py`, `federated_jwks.py`, through `core/crypto/jwk.py` (verify) | RS256, Google's | Classical, owned by Google | Google OIDC token on each push: signature against Google's keys, issuer, audience `PUBSUB_PUSH_AUDIENCE`, signer `PUBSUB_PUSH_SERVICE_ACCOUNT`. A failed check is quarantined. |
| Drive channel tokens | `services/channels.py` | 256 random bits (`secrets.token_urlsafe(32)`); stored as SHA-256; compared in constant time (`crypto.tokens.equal`) | Resists | The token is sent to Google once, when the channel opens; Drive returns it on each notification. The database keeps only its digest. |
| OAuth codes and tokens for the AI assistant (MCP) | `services/oauth_server.py` | 256 random bits (`secrets.token_urlsafe(32)`) per code, access and refresh token; stored as SHA-256 only; PKCE S256 checked by the `mcp` SDK | Resists | Codes last 5 minutes and are used once; access tokens 60 minutes; refresh tokens rotate and a reused one revokes its family. Found by digest through `oauth_token_tenant` and `oauth_code_tenant`. |
| Workspace delegated credentials | `connectors/google_client.py` (google-auth) | RS256 JWT signed with the service account key, exchanged for an access token | Classical, owned by Google | The key is a tenant secret (`google.service_account`), read only to build credentials. Google offers no other scheme for domain-wide delegation. |
| Gemini key of the tenant | `services/model_calls.py` through the tenant secret store (`model.gemini`) | Stored as the other tenant secrets (above) | Resists | Read on each call inside the tenant's transaction, sent to Google in the `x-goog-api-key` header over TLS, never logged or returned. No platform key exists. |
| Digests of draft versions | `services/drafts.py` (`sent_digest`), `services/answer_actions.py` | SHA-256 of canonical JSON (`content_digest`) of the text, recipients and subject | Resists | The fingerprint an approval binds and the send compares again; not an authenticator. |
| Digests of filed originals | `services/case_folders.py` | SHA-256 of the file's bytes | Resists | Records which bytes were filed in a case folder; not an authenticator. |
| Passwords and recovery codes | `core/crypto/passwords.py` | bcrypt | Resists | Only Kognita administrators may have a local password (D-20). |
| Keyed digests and comparisons | `core/crypto/tokens.py` | HMAC-SHA-256 | Resists | |
| Content digests (flow layer) | `core/crypto/tokens.py` (`content_digest`), used by `services/flow_tasks.py`, `services/flow_runs.py`, `flows/effects.py` | SHA-256 of canonical JSON | Resists (128-bit collision margin) | Not secrets and not authenticators: they tell whether content changed. A task's digest covers what the person saw; an approval's covers the fingerprint of the exact content it approves, compared again before the effect; a published version's tells two texts apart. The intake connectors of FC4 fingerprint their inputs with the same digest (`services/intake_actions.py`). |
| Request digests of idempotency keys | `services/idempotency.py` | SHA-256 of method, path and body | Resists | Tells a retry from another request that reuses its key. |
| CSRF double submit | `services/csrf.py` | Constant-time comparison | Not applicable | |

## Network links

| Link | Measured | Group negotiated | How |
| --- | --- | --- | --- |
| Andar 42 to Google: `accounts.google.com`, `oauth2.googleapis.com`, `gmail.googleapis.com`, `www.googleapis.com` (Drive), `sheets.googleapis.com`, `docs.googleapis.com`, `chat.googleapis.com`, `pubsub.googleapis.com`, `generativelanguage.googleapis.com` (Gemini) | 2026-12-21, from a development machine | `X25519MLKEM768` on all nine, TLS 1.3, certificate verified | `scripts/probe_tls_groups.py` with OpenSSL 3.6.5. To repeat from the Azure host in FC0 step 9. |
| Browser and AI assistant to Andar 42 (App Service Web App) | Not yet | | After the first homologation deploy. |
| Google to Andar 42 (Pub/Sub push, Drive channels) | Not yet | | Proofs PR2, PR3 in FC1. Chat calls nothing back: alerts are acknowledged in Andar 42. |
| Andar 42 to Azure Database for PostgreSQL | Not yet | | After the first homologation deploy. |
| Andar 42 to Azure Key Vault | Not yet | | After the first homologation deploy. |
| Development: Andar 42 to the local PostgreSQL container | Not applicable | | Local only; `sslmode=prefer` is allowed in development and refused elsewhere. |

A link that stays classical after measurement is recorded here and handled under decision D-21 of the project
document.
