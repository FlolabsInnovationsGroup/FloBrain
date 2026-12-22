"""ApiStore against a fake backend that follows docs/backend-contract.md."""

import json

import httpx
import pytest
from fake_backend import FakeBackend

from flobrain_mcp.store import READ_ONLY, ApiStore, NewMemory, StoreError
from flobrain_mcp.store.backend import BackendBusy, BackendClient, BackendUnavailable, CredentialRefused

ROW = {
    "id": "a1", "title": "Green tea habit", "type": "chunk", "importance": 0.5, "source": None,
    "created_at": "2026-01-01T00:00:00+00:00", "score": 0.5,
}
REPORT = {"batch_id": "b", "received": 1, "created": 1, "duplicates": 0, "rejected": []}


@pytest.fixture
def backend() -> FakeBackend:
    fake = FakeBackend()
    fake.add("7", "a1", "Green tea habit", "Drinks jasmine every morning", "claude", type="summary", importance=0.9)
    fake.add("7", "b2", "Running", "Runs with tea in a flask")
    fake.add("7", "c3", "Shoes", "Wears blue shoes", "chatgpt")
    fake.add("8", "z9", "Other tea", "Belongs to someone else")
    return fake


@pytest.fixture
def store(backend) -> ApiStore:
    token = backend.add_credential("7")
    return ApiStore(backend.client(), lambda: token)


def answering(answer: object, status: int = 200) -> ApiStore:
    transport = httpx.MockTransport(lambda request: httpx.Response(status, json=answer))
    return ApiStore(BackendClient("http://backend.test", transport=transport), lambda: "token")


def test_search_is_one_text_search_in_the_backends_order(backend, store):
    found = store.search("x", "  tea ", 20)
    assert [(m.id, m.score) for m in found] == [("b2", 0.75), ("a1", 0.75)]
    assert [m.id for m in store.search("x", "jasmine", 20)] == ["a1"]
    assert backend.paths() == ["POST search/"] * 2  # The words are not in the URL, which servers log.
    assert [json.loads(r.content) for r in backend.requests] == [{"q": q, "limit": 20} for q in ("tea", "jasmine")]


def test_search_with_characters_the_backend_refuses(backend, store):
    store.search("x", "tea\x00 \ud800", 20)
    assert json.loads(backend.requests[0].content)["q"] == "tea  ?"


def test_blank_search_does_not_call_the_backend(backend, store):
    assert store.search("x", "   ", 20) == []
    assert backend.requests == []


def test_get_maps_every_field_and_hides_other_owners(store):
    memory = store.get("x", "a1")
    assert (memory.title, memory.content, memory.memory_type, memory.importance, memory.source) == (
        "Green tea habit", "Drinks jasmine every morning", "summary", 0.9, "claude",
    )
    assert store.get("x", "nope") is None
    assert store.get("x", "z9") is None


@pytest.mark.parametrize(
    ("id", "sent"),
    [
        ("../search", "..%2Fsearch"),
        ("a/b", "a%2Fb"),
        ("a?x=1#y", "a%3Fx%3D1%23y"),
        ("%2e%2e", "%252e%252e"),
        ("a b\u00e9", "a%20b%C3%A9"),
    ],
)
def test_ids_are_percent_encoded_into_the_path(backend, store, id, sent):
    backend.add("7", id, "Odd id", "text")
    assert store.get("x", id).id == id
    assert backend.paths() == [f"GET memories/{sent}/"]


@pytest.mark.parametrize("id", ["", ".", "..", "x" * 201])
def test_ids_that_would_change_the_path_are_not_sent(backend, store, id):
    assert store.get("x", id) is None
    assert backend.requests == []


def test_list_pages_filters_and_counts(backend, store):
    page, total = store.list("x", limit=2, offset=1)
    assert ([m.id for m in page], total) == (["b2", "a1"], 3)
    page, total = store.list("x", limit=20, offset=0, source="claude")
    assert ([(m.id, m.source) for m in page], total) == ([("a1", "claude")], 1)
    assert backend.paths() == ["GET memories/?limit=2&offset=1", "GET memories/?limit=20&offset=0&source=claude"]


def test_import_is_one_request_and_maps_the_report(backend, store):
    items = [
        NewMemory("One fact", "One", "summary", 0.9),
        NewMemory("one  FACT", "Again"),
        NewMemory("refuse me SECRET", "No"),
    ]
    result = store.import_batch("x", "claude", items)
    assert (result.batch_id, result.created, result.duplicates, list(result.failed)) == ("batch-1", 1, 1, [2])
    assert "SECRET" not in result.failed[2] and "BACKEND" not in result.failed[2]
    (request,) = backend.requests
    body = json.loads(request.content)
    assert (request.method, request.url.path) == ("POST", "/api/memory/gateway/import/")
    assert (body["source"], body["via"], len(body["memories"])) == ("claude", "mcp", 3)
    assert body["memories"][0] == {"content": "One fact", "title": "One", "type": "summary", "importance": 0.9}


def test_an_empty_import_does_not_call_the_backend(backend, store):
    result = store.import_batch("x", "claude", [])
    assert result.batch_id and (result.created, result.duplicates, result.failed) == (0, 0, {})
    assert backend.requests == []


def test_a_refused_import_says_nothing_was_saved():
    with pytest.raises(StoreError, match="Nothing was saved") as error:
        answering({"source": ["SECRET"]}, 400).import_batch("x", "claude", [NewMemory("fact", "t")])
    assert "SECRET" not in str(error.value)


@pytest.mark.parametrize("answer", [httpx.ReadTimeout("SECRET"), httpx.Response(502), httpx.Response(200, text="<html>")])
def test_an_import_without_a_clear_answer_is_reported_as_not_confirmed(backend, store, answer):
    backend.answer = answer
    with pytest.raises(StoreError, match="did not confirm.*again is safe") as error:
        store.import_batch("x", "claude", [NewMemory("fact", "t")])
    assert "SECRET" not in str(error.value)
    assert len(backend.requests) == 1


def test_401_reports_the_refused_credential(backend):
    refused = []
    store = ApiStore(backend.client(), lambda: "revoked", on_refused=refused.append)
    with pytest.raises(CredentialRefused, match="sign in again") as error:
        store.search("x", "tea", 5)
    assert refused == ["revoked"] and "revoked" not in str(error.value)


def test_without_a_credential_nothing_is_sent(backend):
    with pytest.raises(StoreError, match="required"):
        ApiStore(backend.client(), lambda: None).search("x", "tea", 5)
    assert backend.requests == []


def test_403_is_the_read_only_message_only_for_a_read_only_token(backend):
    token = backend.add_credential("7", can_write=False)
    store = ApiStore(backend.client(), lambda: token)
    with pytest.raises(StoreError) as error:
        store.import_batch("x", "claude", [NewMemory("fact", "t")])
    assert str(error.value) == READ_ONLY
    with pytest.raises(StoreError) as error:
        answering({"detail": "SECRET"}, 403).list("x", 1, 0)
    assert str(error.value) == "FloBrain refused this request."


def test_429_says_to_try_again_later():
    for action in (lambda s: s.list("x", 1, 0), lambda s: s.import_batch("x", "claude", [NewMemory("a", "t")])):
        with pytest.raises(BackendBusy, match="too many requests. Try again later"):
            action(answering({"detail": "SECRET"}, 429))


@pytest.mark.parametrize(
    "answer",
    [
        httpx.ConnectError("SECRET"), httpx.ReadTimeout("SECRET"),
        httpx.Response(500, text="SECRET"), httpx.Response(503, text="SECRET"),
        httpx.Response(302, headers={"location": "http://elsewhere.test/SECRET"}),
        httpx.Response(400, json={"q": ["SECRET"]}), httpx.Response(200, text="SECRET"),
    ],
)
@pytest.mark.parametrize(
    "action", [lambda s: s.search("x", "tea", 5), lambda s: s.get("x", "a1"), lambda s: s.list("x", 5, 0)]
)
def test_failures_are_one_clean_error(backend, store, answer, action):
    backend.answer = answer
    with pytest.raises(BackendUnavailable) as error:
        action(store)
    assert "Try again later" in str(error.value) and "SECRET" not in str(error.value)
    assert error.value.__cause__ is None and error.value.__suppress_context__ or error.value.__context__ is None
    assert len(backend.requests) == 1  # A redirect is not followed with the caller's credential.


@pytest.mark.parametrize(
    "row",
    ["text", {}, ROW | {"id": 5}, ROW | {"title": None}, ROW | {"importance": "high"}, ROW | {"importance": True},
     ROW | {"source": 3}, ROW | {"score": None}],
)
def test_malformed_rows_are_refused(row):
    with pytest.raises(StoreError, match="unexpected answer"):
        answering({"results": [row]}).search("x", "tea", 5)


@pytest.mark.parametrize("answer", [[], {}, {"results": None, "total": 0}, {"results": []}, {"results": [], "total": -1}])
def test_malformed_pages_are_refused(answer):
    with pytest.raises(StoreError, match="unexpected answer"):
        answering(answer).list("x", 5, 0)


def test_a_memory_without_its_text_is_refused():
    with pytest.raises(StoreError, match="unexpected answer"):
        answering(ROW).get("x", "a1")


@pytest.mark.parametrize(
    "change",
    [{"batch_id": 5}, {"created": "1"}, {"duplicates": None}, {"rejected": None}, {"rejected": ["x"]},
     {"rejected": [{"index": 1, "reason": "r"}]}],
)
def test_malformed_import_reports_are_not_confirmed(change):
    assert answering(REPORT).import_batch("x", "claude", [NewMemory("fact", "t")]).created == 1
    with pytest.raises(StoreError, match="did not confirm"):
        answering(REPORT | change).import_batch("x", "claude", [NewMemory("fact", "t")])


def test_no_cookie_is_carried_from_one_caller_to_the_next():
    cookies = []

    def handler(request):
        cookies.append(request.headers.get("cookie"))
        return httpx.Response(
            200, json={"results": [], "total": 0}, headers={"set-cookie": "sessionid=first-caller; Path=/"}
        )

    tokens = iter(["first", "second"])
    client = BackendClient("http://backend.test", transport=httpx.MockTransport(handler))
    store = ApiStore(client, lambda: next(tokens))
    store.list("x", 1, 0)
    store.list("x", 1, 0)
    assert cookies == [None, None]
