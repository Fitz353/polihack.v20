"""Who is calling agent 2 over A2A: only the backend, with the shared service token, naming the client the call is
for (`Authorization: Bearer <AGENT2_SERVICE_TOKEN>`, `X-On-Behalf-Of: <user id>`).

The client's user id becomes the authenticated A2A user, which ADK uses as the session's user id, so every tool
acts for that client (app/tools.py). The agent card and /health stay public; anything else without the token is 401.
"""

import hmac

from starlette.authentication import AuthCredentials, AuthenticationBackend, AuthenticationError, SimpleUser
from starlette.requests import HTTPConnection
from starlette.responses import JSONResponse, Response

from app.config import settings

PUBLIC_PATHS = frozenset({"/health", "/.well-known/agent-card.json"})


class ServiceTokenBackend(AuthenticationBackend):
    async def authenticate(self, conn: HTTPConnection) -> tuple[AuthCredentials, SimpleUser] | None:
        if conn.url.path in PUBLIC_PATHS:
            return None
        expected = settings.agent2_service_token
        scheme, _, given = conn.headers.get("authorization", "").partition(" ")
        if (
            expected is None
            or scheme.lower() != "bearer"
            or not hmac.compare_digest(given.encode(), expected.get_secret_value().encode())
        ):
            raise AuthenticationError("Not the office: a valid service token is required")
        client = conn.headers.get("x-on-behalf-of", "")
        if not client.isdigit():
            raise AuthenticationError("X-On-Behalf-Of must name the client's user id")
        return AuthCredentials(["client"]), SimpleUser(client)


def unauthorized(_conn: HTTPConnection, error: AuthenticationError) -> Response:
    return JSONResponse({"detail": str(error)}, status_code=401, headers={"WWW-Authenticate": "Bearer"})
