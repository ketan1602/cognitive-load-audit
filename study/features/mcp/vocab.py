"""Names shared by the identity provider setup, the server and the arm. These are protocol
vocabulary (audience and scope names), not deployment configuration."""

from __future__ import annotations

AUDIENCE = "telco-mcp"
SCOPE_READ = "telco:read"
SCOPE_WRITE = "telco:write"
SERVER_NAME = "telco"  # the server label the kernel client uses (letters, digits, hyphens)

CONTAINER = "eng11-mcp-keycloak"
REALM = "eng11-mcp"
AGENT_CLIENT = "eng11-agent"
SHORT_CLIENT = "eng11-agent-short"  # same, but its tokens live 3 seconds (expiry tests)
SHORT_LIFESPAN_SECONDS = 3

# Environment variables the arm and the integration tests read (no defaults anywhere).
ENV_ISSUER = "ENG11_MCP_ISSUER"
ENV_CLIENT_ID = "ENG11_MCP_CLIENT_ID"
ENV_CLIENT_SECRET = "ENG11_MCP_CLIENT_SECRET"
ENV_SHORT_ID = "ENG11_MCP_SHORT_CLIENT_ID"
ENV_SHORT_SECRET = "ENG11_MCP_SHORT_CLIENT_SECRET"
ENV_IMAGE = "ENG11_MCP_KEYCLOAK_IMAGE"
