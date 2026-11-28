"""Identity provider settings for the client side, read from the environment. A missing value is
a loud error naming the variable only; the client secret is never echoed."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field

from harness_core.kernel.auth import oidc_discovery
from harness_core.kernel.provider.errors import ConfigError

from study.features.mcp.vocab import ENV_CLIENT_ID, ENV_CLIENT_SECRET, ENV_ISSUER


@dataclass(frozen=True)
class McpConfig:
    issuer: str
    token_url: str
    jwks_uri: str
    client_id: str
    client_secret: str = field(repr=False)

    @classmethod
    def from_env(
        cls, env: Mapping[str, str] | None = None, id_name: str = ENV_CLIENT_ID,
        secret_name: str = ENV_CLIENT_SECRET,
    ) -> McpConfig:  # fmt: skip
        source = os.environ if env is None else env
        values = {n: source.get(n, "").strip() for n in (ENV_ISSUER, id_name, secret_name)}
        missing = [name for name, value in values.items() if not value]
        if missing:
            raise ConfigError(f"{', '.join(missing)} must be set (see the idp 'up --export')")
        meta = oidc_discovery(values[ENV_ISSUER])
        token_url, jwks_uri = meta.get("token_endpoint"), meta.get("jwks_uri")
        if not isinstance(token_url, str) or not isinstance(jwks_uri, str):
            raise ConfigError("the issuer's discovery document lacks token_endpoint or jwks_uri")
        return cls(values[ENV_ISSUER], token_url, jwks_uri, values[id_name], values[secret_name])
