"""End-to-end check of a running gateway, using the MCP SDK's own client over HTTP.

    python scripts/smoke.py http://127.0.0.1:8765 --token <read-write token> --other-token <second owner's token>

The first token must belong to "test-user", who has the seeded test memory. Each run adds one synthetic
memory to that owner, so use a test store.
"""

import argparse
import asyncio
import json
import sys
import uuid
from typing import Any

import httpx2
from mcp import Client
from mcp.client.oauth import BearerAuth

READS = ("search", "fetch", "list_memories")
TOOLS = {*READS, "import_memories"}
SEED_WORDS = "synthetic test memory"

failures = 0


def check(name: str, passed: bool, detail: object = "") -> None:
    global failures
    failures += not passed
    print(f"{'PASS' if passed else 'FAIL'}  {name}" + (f"  ({detail})" if detail != "" else ""), flush=True)


async def call(client: Client, tool: str, **arguments: Any) -> dict[str, Any]:
    result = await client.call_tool(tool, arguments)
    if result.is_error:
        raise RuntimeError(f"{tool} failed: {result.content[0].text}")
    if json.loads(result.content[0].text) != result.structured_content:
        raise RuntimeError(f"{tool}: the text block is not the same JSON as the structured content")
    return result.structured_content


async def status_without_client(url: str, token: str | None) -> tuple[int, str]:
    headers = {"Accept": "application/json, text/event-stream"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    body = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2025-11-25",
            "capabilities": {},
            "clientInfo": {"name": "smoke", "version": "1"},
        },
    }
    async with httpx2.AsyncClient() as http:
        response = await http.post(url, json=body, headers=headers)
    return response.status_code, response.headers.get("www-authenticate", "")


async def smoke(url: str, token: str, other_token: str) -> None:
    async with Client(url, auth=BearerAuth(token), mode="legacy") as client:
        check("initialize (handshake)", client.server_info is not None, f"protocol {client.protocol_version}")
        seen = await call(client, "search", query=SEED_WORDS)
        check("search works over the handshake protocol", bool(seen["results"]))

    # The default mode asks server/discover first and uses the newest protocol both sides know.
    async with Client(url, auth=BearerAuth(token)) as client:
        check("connect (server/discover)", client.server_info is not None, f"protocol {client.protocol_version}")

        tools = {tool.name: tool for tool in (await client.list_tools()).tools}
        check("the four tools are listed", set(tools) == TOOLS, ", ".join(sorted(tools)))
        check(
            "every tool has a title, annotations and an output schema",
            all(t.title and t.annotations and t.annotations.title and t.output_schema for t in tools.values()),
        )
        writer = tools["import_memories"].annotations
        check(
            "read tools are read-only; import is not read-only, not destructive, closed world",
            all(tools[name].annotations.read_only_hint is True for name in READS)
            and (writer.read_only_hint, writer.destructive_hint, writer.open_world_hint) == (False, False, False),
        )

        prompts = [prompt.name for prompt in (await client.list_prompts()).prompts]
        check("the prompt is listed", prompts == ["share_memories_with_flobrain"], ", ".join(prompts))
        texts = [
            (await client.get_prompt(prompts[0], {"assistant": name})).messages[0].content.text
            for name in ("chatgpt", "claude")
        ]
        check("the prompt has a text for chatgpt and for claude", all("import_memories" in text for text in texts))

        found = (await call(client, "search", query=SEED_WORDS))["results"]
        seed = next((hit for hit in found if "test memory" in hit["title"].lower()), None)
        check("search finds the seeded test memory", seed is not None, seed["id"] if seed else "not found")
        if seed:
            text = (await call(client, "fetch", id=seed["id"]))["text"]
            check("fetch returns its text", SEED_WORDS in text)

        word = f"smoke{uuid.uuid4().hex[:12]}"
        item = {"content": f"Synthetic smoke memory {word}: the fictional user prefers short replies.", "type": "chunk"}
        report = await call(
            client, "import_memories", source="Smoke", memories=[item, item, {"content": "x" * 10_001}]
        )
        counts = (report["received"], report["created"], report["duplicates"], len(report["rejected"]))
        check("import: received 3, created 1, duplicates 1, rejected 1", counts == (3, 1, 1, 1), report["rejected"])
        check("the rejected item is the over-length one", [r["index"] for r in report["rejected"]] == [2])

        again = await call(client, "import_memories", source="smoke", memories=[item])
        check("sending the item again is a duplicate", (again["created"], again["duplicates"]) == (0, 1))

        found = (await call(client, "search", query=word))["results"]
        check("search finds the new memory", len(found) == 1)
        new_id = found[0]["id"] if found else ""
        page = await call(client, "list_memories", source="smoke")
        check(
            "list_memories with a source filter returns it",
            any(m["id"] == new_id for m in page["memories"]) and {m["source"] for m in page["memories"]} == {"smoke"},
            f"total {page['total']}",
        )
        missing = await client.call_tool("fetch", {"id": "does-not-exist"})

    async with Client(url, auth=BearerAuth(other_token)) as other:
        check("the second owner cannot find it", not (await call(other, "search", query=word))["results"])
        listed = (await call(other, "list_memories", limit=50))["memories"]
        check("the second owner does not see it listed", all(m["id"] != new_id for m in listed))
        foreign = await other.call_tool("fetch", {"id": new_id})
        check(
            "the second owner cannot fetch it, with the same error as an unknown id",
            bool(new_id and foreign.is_error and missing.is_error) and foreign.content == missing.content,
        )

    for name, bad in (("no token", None), ("a wrong token", "wrong-" + uuid.uuid4().hex)):
        status, challenge = await status_without_client(url, bad)
        check(f"{name} gets HTTP 401 with a Bearer challenge", status == 401 and challenge.startswith("Bearer"), status)


def main() -> int:
    parser = argparse.ArgumentParser(description="Smoke test for the FloBrain memory gateway")
    parser.add_argument("base_url", help="for example http://127.0.0.1:8765, with or without /mcp")
    parser.add_argument("--token", required=True, help="read-write token of test-user")
    parser.add_argument("--other-token", required=True, help="token of a second owner")
    args = parser.parse_args()
    url = args.base_url.rstrip("/").removesuffix("/mcp") + "/mcp"
    try:
        asyncio.run(smoke(url, args.token, args.other_token))
    except Exception as error:
        while isinstance(error, ExceptionGroup):
            error = error.exceptions[0]
        check("the run finished", False, f"{type(error).__name__}: {error}")
    print(f"{failures} check(s) failed" if failures else "All checks passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
