"""A fake httpx backend that follows docs/backend-contract.md. All data is synthetic."""

import json
import secrets
import uuid
from urllib.parse import unquote

import httpx

from flobrain_mcp.store import content_hash_for
from flobrain_mcp.store.backend import BackendClient

GATEWAY = "/api/memory/gateway/"
ACCESS_TOKENS = "/api/memory/access-tokens/"


class FakeBackend:
    def __init__(self) -> None:
        self.credentials: dict[str, tuple[str, bool]] = {}
        self.memories: list[dict] = []
        self.requests: list[httpx.Request] = []
        self.answer: httpx.Response | Exception | None = None
        """When set, returned (or raised) instead of the normal answer to anything but whoami."""
        self.whoami_answer: httpx.Response | Exception | None = None
        self.users: dict[str, tuple[str, str]] = {}
        """Email -> (user id, password)."""
        self.sessions: dict[str, str] = {}
        """JWT -> user id."""
        self.access_tokens: dict[str, dict] = {}
        """Id -> what was asked for, with the user and the token; without revoked ones."""
        self.token_limit = 25
        self.can_delete_itself = True
        """Whether the backend already has DELETE access-tokens/current/."""

    def client(self) -> BackendClient:
        return BackendClient("http://backend.test", transport=httpx.MockTransport(self))

    def add_credential(self, user: str, can_write: bool = True) -> str:
        token = f"fbm_{uuid.uuid4().hex}"
        self.credentials[token] = (user, can_write)
        return token

    def add_user(self, user: str) -> tuple[str, str]:
        """A website account with a random password. Returns the email and the password."""
        email, password = f"{user}@example.test", secrets.token_urlsafe(12)
        self.users[email] = (user, password)
        return email, password

    def revoke(self, id: str) -> None:
        del self.credentials[self.access_tokens.pop(id)["token"]]

    def add(self, user: str, id: str, title: str, content: str, source: str | None = None, **extra) -> None:
        """Memories are added oldest first."""
        self.memories.insert(0, {
            "user": user, "id": id, "title": title, "content": content, "type": "chunk", "importance": 0.5,
            "source": source, "created_at": f"2026-01-01T00:00:{len(self.memories):02}+00:00",
        } | extra)

    def paths(self) -> list[str]:
        return [f"{r.method} {r.url.raw_path.decode().removeprefix(GATEWAY)}" for r in self.requests]

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        path = request.url.raw_path.decode().partition("?")[0].removeprefix(GATEWAY)
        planned = self.whoami_answer if path == "whoami/" else self.answer
        if isinstance(planned, Exception):
            raise planned
        if planned is not None:
            return planned

        if path == "/api/auth/signin/":
            return self._sign_in(json.loads(request.content))
        if path.startswith(ACCESS_TOKENS):
            return self._access_tokens(request, path.removeprefix(ACCESS_TOKENS).rstrip("/"))

        known = self.credentials.get(request.headers.get("authorization", "").removeprefix("Bearer "))
        if known is None:
            return httpx.Response(401, json={"detail": "Invalid token."})
        user, can_write = known
        params = request.url.params
        mine = [m for m in self.memories if m["user"] == user]
        if path == "whoami/":
            return httpx.Response(200, json={
                "user_id": user, "can_write": can_write, "token_id": str(uuid.uuid4()), "auth": "access_token",
            })
        if path == "search/":
            if request.method != "POST":
                return httpx.Response(405)
            params = json.loads(request.content)
            hits = [m for m in mine if params["q"].lower() in f"{m['title']} {m['content']}".lower()]
            return httpx.Response(200, json={
                "results": [_public(m) | {"score": 0.75} for m in hits[: int(params["limit"])]]
            })
        if path == "memories/":
            found = [m for m in mine if params.get("source") in (None, m["source"])]
            start, end = int(params["offset"]), int(params["offset"]) + int(params["limit"])
            return httpx.Response(200, json={
                "results": [_public(m) for m in found[start:end]], "total": len(found),
                "next_offset": end if end < len(found) else None,
            })
        if path == "import/":
            if not can_write:
                return httpx.Response(
                    403, json={"detail": "This access token is read-only.", "code": "read_only_token"}
                )
            return self._import(user, mine, json.loads(request.content))
        id = unquote(path.removeprefix("memories/").removesuffix("/"))
        for memory in mine:
            if memory["id"] == id:
                return httpx.Response(200, json=_public(memory) | {
                    "content": memory["content"], "updated_at": memory["created_at"],
                })
        return httpx.Response(404, json={"detail": "Not found."})

    def _sign_in(self, body: dict) -> httpx.Response:
        if "@" not in body["email"]:
            return httpx.Response(400, json={"email": ["Enter a valid email address."]})
        user, password = self.users.get(body["email"], (None, None))
        if user is None or body["password"] != password:
            return httpx.Response(401, json={"detail": "Invalid email or password."})
        jwt = f"jwt.{secrets.token_urlsafe(16)}"
        self.sessions[jwt] = user
        return httpx.Response(200, json={"access_token": jwt, "refresh_token": f"refresh-{jwt}", "userId": user})

    def _access_tokens(self, request: httpx.Request, id: str) -> httpx.Response:
        bearer = request.headers.get("authorization", "").removeprefix("Bearer ")
        if id == "current":
            if not self.can_delete_itself:
                return httpx.Response(404)
            mine = [i for i, t in self.access_tokens.items() if t["token"] == bearer]
            if not mine:
                return httpx.Response(401, json={"detail": "Invalid token."})
            self.revoke(mine[0])
            return httpx.Response(204)
        user = self.sessions.get(bearer)
        if user is None:
            return httpx.Response(401, json={"detail": "Invalid token."})
        if request.method == "DELETE":
            if self.access_tokens.get(id, {}).get("user") != user:
                return httpx.Response(404, json={"detail": "Not found."})
            self.revoke(id)
            return httpx.Response(204)
        if sum(t["user"] == user for t in self.access_tokens.values()) >= self.token_limit:
            return httpx.Response(409, json={"detail": "Too many tokens.", "code": "token_limit"})
        body, id = json.loads(request.content), str(uuid.uuid4())
        token = self.add_credential(user, body["can_write"])
        self.access_tokens[id] = body | {"user": user, "token": token}
        return httpx.Response(201, json={
            "id": id, "label": body["label"], "can_write": body["can_write"], "token": token,
            "token_prefix": token[:12], "created_at": "2026-01-01T00:00:00+00:00", "expires_at": None,
            "last_used_at": None,
        })

    def _import(self, user: str, mine: list[dict], body: dict) -> httpx.Response:
        if not 1 <= len(body["memories"]) <= 100:
            return httpx.Response(400, json={"memories": ["Send 1 to 100 memories."]})
        seen = {content_hash_for(m["content"]) for m in mine}
        created, duplicates, rejected = 0, 0, []
        for index, item in enumerate(body["memories"]):
            if "refuse me" in item["content"]:
                rejected.append({"index": index, "reason": f"BACKEND-REASON {item['content']}"})
            elif (digest := content_hash_for(item["content"])) in seen:
                duplicates += 1
            else:
                seen.add(digest)
                created += 1
                self.add(user, uuid.uuid4().hex, item["title"], item["content"], body["source"],
                         type=item["type"], importance=item["importance"])
        return httpx.Response(200, json={
            "batch_id": "batch-1", "received": len(body["memories"]), "created": created,
            "duplicates": duplicates, "rejected": rejected,
        })


def _public(memory: dict) -> dict:
    return {k: v for k, v in memory.items() if k not in ("user", "content")}
