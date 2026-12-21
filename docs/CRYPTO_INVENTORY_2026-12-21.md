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
| Encrypted fields (credentials, tokens of the tenant) | `core/crypto/envelope.py`, `tenant.py` | AES-256-GCM, key from HKDF-SHA-256 | Resists (256-bit symmetric) | No encrypted field exists yet; the first ones come with the secret store in FC2. |
| Master keys | `core/crypto/keyring.py` | 256-bit secrets in Azure Key Vault | Resists | Key Vault has no ML-KEM or ML-DSA key types; none is needed. |
| Session tokens issued by Andar 42 | `core/crypto/jwk.py` | HS256 | Resists | Only `HS256` may be signed (`SIGNING_JWS_ALGORITHMS`). Sign-in comes in FC2. |
| Google ID tokens | `core/crypto/jwk.py` (verify) | RS256, Google's | Classical, owned by Google | Accepted list in `FEDERATED_ID_TOKEN_ALGORITHMS`. |
| Passwords and recovery codes | `core/crypto/passwords.py` | bcrypt | Resists | Only Kognita administrators may have a local password (D-20). |
| Keyed digests and comparisons | `core/crypto/tokens.py` | HMAC-SHA-256 | Resists | |
| CSRF double submit | `services/csrf.py` | Constant-time comparison | Not applicable | |

## Network links

| Link | Measured | Group negotiated | How |
| --- | --- | --- | --- |
| Andar 42 to Google: `accounts.google.com`, `oauth2.googleapis.com`, `gmail.googleapis.com`, `www.googleapis.com` (Drive), `sheets.googleapis.com`, `docs.googleapis.com`, `chat.googleapis.com`, `pubsub.googleapis.com`, `generativelanguage.googleapis.com` (Gemini) | 2026-12-21, from a development machine | `X25519MLKEM768` on all nine, TLS 1.3, certificate verified | `scripts/probe_tls_groups.py` with OpenSSL 3.6.5. To repeat from the Azure host in FC0 step 9. |
| Browser and AI assistant to Andar 42 (App Service Web App) | Not yet | | After the first homologation deploy. |
| Google to Andar 42 (Pub/Sub push, Drive channels, Chat) | Not yet | | Proofs PR2, PR3, PR6 in FC1. |
| Andar 42 to Azure Database for PostgreSQL | Not yet | | After the first homologation deploy. |
| Andar 42 to Azure Key Vault | Not yet | | After the first homologation deploy. |
| Development: Andar 42 to the local PostgreSQL container | Not applicable | | Local only; `sslmode=prefer` is allowed in development and refused elsewhere. |

A link that stays classical after measurement is recorded here and handled under decision D-21 of the project
document.
