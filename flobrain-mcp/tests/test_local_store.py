import hashlib
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest

from flobrain_mcp.store import LocalStore, NewMemory, content_hash_for


@pytest.fixture
def store(tmp_path):
    return LocalStore(tmp_path)


def add(store, owner, source, *texts):
    return store.import_batch(owner, source, [NewMemory(text, text[:40]) for text in texts])


@pytest.mark.parametrize("owner", ["test-user", "demo"])
def test_seed_is_one_synthetic_memory(store, owner):
    page, total = store.list(owner, 50, 0)
    assert total == 1
    assert page[0].id == f"seed-{owner}"
    assert page[0].source == "seed"
    assert "synthetic" in page[0].title.lower() and "synthetic" in page[0].content.lower()


def test_no_seed_for_other_owners(store):
    assert store.list("second-user", 50, 0) == ([], 0)


def test_reopening_keeps_data_and_does_not_reseed(store, tmp_path):
    add(store, "test-user", "claude", "Kept across restarts")
    again = LocalStore(tmp_path)
    assert again.list("test-user", 50, 0)[1] == 2


def test_owner_isolation(store):
    add(store, "alice", "claude", "Alice grows purple basil")
    memory = store.search("alice", "basil", 20)[0]
    assert store.get("alice", memory.id) == memory
    assert store.get("bob", memory.id) is None
    assert store.search("bob", "basil", 20) == []
    assert store.list("bob", 50, 0) == ([], 0)
    assert store.list("bob", 50, 0, "claude") == ([], 0)
    assert store.get("test-user", "seed-demo") is None


@pytest.mark.parametrize("owner", ["' OR 1=1 --", "%", "*", ""])
def test_odd_owner_or_id_matches_nothing(store, owner):
    assert store.list(owner, 50, 0) == ([], 0)
    assert store.get("test-user", owner) is None


def test_hash_follows_the_backend_normalisation():
    expected = hashlib.sha256(b"hello big world").hexdigest()
    assert content_hash_for("  Hello\t BIG\n\nworld ") == expected


def test_dedupe_is_per_owner_and_ignores_case_and_spacing(store):
    first = add(store, "alice", "claude", "Likes green tea")
    second = add(store, "alice", "chatgpt", "  likes   GREEN\ntea ", "Likes green tea")
    other = add(store, "bob", "claude", "Likes green tea")
    assert (first.created, first.duplicates) == (1, 0)
    assert (second.created, second.duplicates) == (0, 2)
    assert (other.created, other.duplicates) == (1, 0)
    assert store.list("alice", 50, 0)[1] == 1
    assert first.batch_id != second.batch_id


def test_duplicate_inside_one_batch_and_failed_is_empty(store):
    result = add(store, "alice", "claude", "same", "same", "different")
    assert (result.created, result.duplicates, result.failed) == (2, 1, {})


def test_fields_round_trip(store):
    content = "Unicode \u00e9\u4e2d \U0001f600 text'; DROP TABLE memories; --"
    store.import_batch("alice", "claude", [NewMemory(content, "My title", "workflow", 0.9)])
    memory = store.list("alice", 1, 0)[0][0]
    assert (memory.content, memory.title, memory.memory_type, memory.importance, memory.source) == (
        content, "My title", "workflow", 0.9, "claude",
    )
    assert memory.created_at


def test_search_ranks_by_term_overlap_and_title_counts_more(store):
    store.import_batch(
        "alice",
        "claude",
        [
            NewMemory("walks the dog in the morning", "Dog"),
            NewMemory("morning run by the river", "Exercise"),
            NewMemory("nothing relevant here", "Other"),
            NewMemory("a river", "Morning run"),
        ],
    )
    assert [m.title for m in store.search("alice", "morning run", 20)] == ["Morning run", "Exercise", "Dog"]


def test_search_limit_case_and_no_match(store):
    add(store, "alice", "claude", *[f"banana fact number {n}" for n in range(30)])
    assert len(store.search("alice", "BANANA", 20)) == 20
    assert len(store.search("alice", "banana", 3)) == 3
    assert store.search("alice", "kiwi", 20) == []
    assert store.search("alice", "", 20) == []
    assert store.search("alice", "?!% _", 20) == []


def test_source_filter_and_pagination(store):
    add(store, "alice", "claude", *[f"claude fact {n}" for n in range(5)])
    add(store, "alice", "chatgpt", *[f"chatgpt fact {n}" for n in range(3)])
    assert store.list("alice", 50, 0)[1] == 8
    page, total = store.list("alice", 50, 0, "chatgpt")
    assert total == 3 and {m.source for m in page} == {"chatgpt"}
    assert store.list("alice", 50, 0, "nobody") == ([], 0)

    seen = []
    for offset in (0, 3, 6):
        page, total = store.list("alice", 3, offset)
        assert total == 8
        seen += [m.id for m in page]
    assert len(seen) == len(set(seen)) == 8
    assert seen == [m.id for m in store.list("alice", 50, 0)[0]]
    assert store.list("alice", 3, 100) == ([], 8)


def test_newest_first(store):
    for text in ("first", "second", "third"):
        add(store, "alice", "claude", text)
    assert [m.content for m in store.list("alice", 50, 0)[0]] == ["third", "second", "first"]


def test_two_threads_import_at_once(store, tmp_path):
    items = [f"shared fact {n}" for n in range(50)]
    barrier = threading.Barrier(2)
    results, errors = [], []

    def worker(target):
        try:
            barrier.wait(timeout=10)
            for text in items:  # One transaction per item, so the two threads interleave.
                results.append(add(target, "alice", "claude", text))
        except Exception as error:  # Surface it in the test thread.
            errors.append(error)

    threads = [threading.Thread(target=worker, args=(s,)) for s in (store, LocalStore(tmp_path))]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)
    assert not errors
    assert sum(r.created for r in results) == 50
    assert sum(r.duplicates for r in results) == 50
    assert store.list("alice", 100, 0)[1] == 50


def test_a_new_store_can_be_opened_by_many_at_once(tmp_path):
    for attempt in range(20):
        with ThreadPoolExecutor(8) as pool:
            stores = list(pool.map(LocalStore, [tmp_path / str(attempt)] * 8))
        assert stores[0].list("demo", 50, 0)[1] == 1
