"""The only place where algorithms, versions and sizes of the versioned envelope are written (CRYPTOGRAPHY-PQC.md R3).

Business code never reads these constants; it calls `app.core.crypto`. A new envelope version is a new entry in
`ALLOWED_VERSIONS` and a new `CURRENT_VERSION`: writes always use the current version, reads accept every version
listed here, so a migration never needs a flag day (R4).
"""

from __future__ import annotations

import re

#: Version written by `encrypt_field`.
CURRENT_VERSION = "v1"

#: Versions `decrypt_field` accepts, with the algorithm each one names.
ALLOWED_VERSIONS: dict[str, str] = {"v1": "A256GCM"}

#: Symmetric keys are 256 bits (R5). Keys of any other length are refused when they are loaded.
KEY_BYTES = 32

#: AES-GCM nonce: 96 random bits per encryption. Rotate a data key before about 2**32 encryptions with it.
NONCE_BYTES = 12

#: A key id appears inside the token, so it cannot contain the `:` separator.
KID_PATTERN = re.compile(r"[A-Za-z0-9_-]{1,64}")

#: A purpose names what a key derived from a master key may protect (`mfa.seed`, `login.flow`, ...).
PURPOSE_PATTERN = re.compile(r"[a-z0-9][a-z0-9_.-]{0,63}")

#: Prefix of the HKDF `info` so a derived key is bound to this module, the purpose and the envelope version.
HKDF_INFO_PREFIX = b"andar42-crypto"

#: JWS algorithms Andar 42 itself signs with (the one place they are listed); `jwk.sign` refuses any other. Only a symmetric
#: code: Andar 42 issues no classical public-key signature. A public-key algorithm enters here only as a hybrid pair
#: (Ed25519 with ML-DSA-65, both verifying).
SIGNING_JWS_ALGORITHMS: tuple[str, ...] = ("HS256",)

#: JWS algorithms accepted on ID tokens from the federated identity providers (Google signs RS256). An
#: allowlist, not a literal comparison, so a provider's later algorithm is one entry here; it is never widened to what the
#: token's own header asks for.
FEDERATED_ID_TOKEN_ALGORITHMS: tuple[str, ...] = ("RS256",)

#: How long a resolved key stays in memory before the key store is asked again.
KEY_CACHE_TTL_SECONDS = 60.0

#: Version of the key reference file read by `SecretStoreKeyring` (the format `mfa-key-reference.json` already uses).
KEY_REFERENCE_VERSION = 1
