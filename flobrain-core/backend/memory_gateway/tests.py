import io
import json
import secrets
import uuid
import zipfile
from datetime import timedelta
from unittest import mock

from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from memory import tier_2
from memory.models import MemoryNode
from memory.services import save_memory
from memory.sorter import content_hash_for
from memory.testing import IsolatedVectorStoreMixin
from users.jwt_utils import make_access_token, make_refresh_token
from users.models import User

from . import importers
from .importers import parse_text
from .models import MemoryAccessToken, MemoryImportLock, generate_token, hash_token, password_mark

AUTH_DETAIL = {"detail": "Authentication required. Valid Bearer token required."}
TOKENS_URL = reverse("memory-access-tokens")
CURRENT_TOKEN_URL = reverse("memory-access-token-current")
WHOAMI_URL = reverse("memory-gateway-whoami")
SEARCH_URL = reverse("memory-gateway-search")
LIST_URL = reverse("memory-gateway-list")
IMPORT_URL = reverse("memory-gateway-import")
TEXT_URL = reverse("memory-gateway-import-text")
FILE_URL = reverse("memory-gateway-import-file")


def detail_url(memory_id):
    return reverse("memory-gateway-detail", args=[memory_id])


def make_zip(entries, compression=zipfile.ZIP_DEFLATED):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression) as archive:
        for name, content in entries:
            archive.writestr(name, content)
    return buffer.getvalue()


class GatewayTestCase(IsolatedVectorStoreMixin, TestCase):
    def setUp(self):
        super().setUp()
        cache.clear()
        self.addCleanup(cache.clear)
        self.user = self.make_user()
        self.other = self.make_user()

    def make_user(self):
        name = f"user-{uuid.uuid4().hex[:8]}"
        return User.objects.create(
            username=name, email=f"{name}@example.test", password_hash=secrets.token_hex(8)
        )

    def make_token(self, user=None, **fields):
        plain, user = generate_token(), user or self.user
        token = MemoryAccessToken.objects.create(
            user=user, label="Test", token_hash=hash_token(plain), token_prefix=plain[:12],
            password_mark=password_mark(user), **fields
        )
        return plain, token

    def client_for(self, credential):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {credential}")
        return client

    def session(self, user=None):
        return self.client_for(make_access_token(str((user or self.user).id)))

    def assistant(self, user=None, **fields):
        return self.client_for(self.make_token(user, **fields)[0])

    def save(self, content, user=None, **data):
        node = save_memory(str((user or self.user).id), {"content": content, **data})
        return node

    def import_(self, client, memories, **body):
        return client.post(
            IMPORT_URL, {"source": "claude", "memories": memories, **body}, format="json"
        )

    def upload(self, client, name, content, **fields):
        data = content if isinstance(content, bytes) else content.encode("utf-8")
        return client.post(
            FILE_URL,
            {"source": "claude", "file": SimpleUploadedFile(name, data), **fields},
            format="multipart",
        )

    def contents(self, user=None):
        rows = MemoryNode.objects.filter(owner_id=str((user or self.user).id))
        return sorted(rows.values_list("content", flat=True))


class CredentialTests(GatewayTestCase):
    def requests(self, client):
        yield "whoami", client.get(WHOAMI_URL)
        yield "search", client.post(SEARCH_URL, {"q": "tea"}, format="json")
        yield "list", client.get(LIST_URL)
        yield "fetch", client.get(detail_url("abc"))
        yield "import", self.import_(client, [{"content": "tea is nice"}])
        yield "text", client.post(TEXT_URL, {"source": "claude", "text": "tea"}, format="json")
        yield "file", self.upload(client, "a.txt", "tea is nice")

    def management_requests(self, client):
        yield "tokens", client.get(TOKENS_URL)
        yield "create", client.post(TOKENS_URL, {"label": "x"}, format="json")
        yield "revoke", client.delete(f"{TOKENS_URL}{uuid.uuid4()}/")

    def assert_401(self, client, management=True):
        requests = list(self.requests(client))
        if management:
            requests += list(self.management_requests(client))
        for name, response in requests:
            with self.subTest(name):
                self.assertEqual(response.status_code, 401, response.content)
                self.assertEqual(response.json(), AUTH_DETAIL)
        self.assertEqual(MemoryNode.objects.count(), 0)

    def test_missing_credential(self):
        self.assert_401(APIClient())

    def test_garbage_credentials(self):
        self.assert_401(self.client_for("garbage"))
        cache.clear()
        self.assert_401(self.client_for(generate_token()))
        cache.clear()
        basic = APIClient()
        basic.credentials(HTTP_AUTHORIZATION="Basic Zm9vOmJhcg==")
        self.assert_401(basic)

    def test_refresh_token_is_not_accepted(self):
        self.assert_401(self.client_for(make_refresh_token(str(self.user.id))))

    def test_revoked_token(self):
        self.assert_401(self.assistant(revoked_at=timezone.now()))

    def test_expired_token(self):
        self.assert_401(self.assistant(expires_at=timezone.now() - timedelta(seconds=1)))

    def test_deleted_user(self):
        client, session = self.assistant(), self.session()
        self.user.delete()
        self.assert_401(client)
        cache.clear()
        self.assert_401(session)

    def test_access_token_cannot_manage_tokens(self):
        plain, token = self.make_token()
        client = self.client_for(plain)
        for name, response in self.management_requests(client):
            with self.subTest(name):
                self.assertEqual(response.status_code, 401)
        self.assertEqual(client.delete(f"{TOKENS_URL}{token.id}/").status_code, 401)
        self.assertEqual(MemoryAccessToken.objects.active().count(), 1)

    def test_whoami(self):
        plain, token = self.make_token(can_write=False)
        self.assertEqual(
            self.client_for(plain).get(WHOAMI_URL).json(),
            {
                "user_id": str(self.user.id),
                "can_write": False,
                "token_id": str(token.id),
                "auth": "access_token",
            },
        )
        response = self.session().get(WHOAMI_URL)
        self.assertEqual(
            response.json(),
            {"user_id": str(self.user.id), "can_write": True, "token_id": None, "auth": "session"},
        )
        self.assertEqual(response["Cache-Control"], "no-store")

    def test_future_expiry_is_accepted(self):
        client = self.assistant(expires_at=timezone.now() + timedelta(days=1))
        self.assertEqual(client.get(WHOAMI_URL).status_code, 200)

    def test_last_used_is_updated_at_most_once_a_minute(self):
        plain, token = self.make_token()
        client = self.client_for(plain)
        client.get(WHOAMI_URL)
        token.refresh_from_db()
        first = token.last_used_at
        self.assertIsNotNone(first)

        client.get(WHOAMI_URL)
        token.refresh_from_db()
        self.assertEqual(token.last_used_at, first)

        old = timezone.now() - timedelta(seconds=61)
        MemoryAccessToken.objects.update(last_used_at=old)
        client.get(WHOAMI_URL)
        token.refresh_from_db()
        self.assertGreater(token.last_used_at, old)

    def test_read_only_token_cannot_write(self):
        client = self.assistant(can_write=False)
        for name, response in list(self.requests(client))[4:]:
            with self.subTest(name):
                self.assertEqual(response.status_code, 403)
                self.assertEqual(
                    response.json(),
                    {"detail": "This access token is read-only.", "code": "read_only_token"},
                )
        self.assertEqual(MemoryNode.objects.count(), 0)

    def test_read_only_token_can_read_and_preview(self):
        client = self.assistant(can_write=False)
        self.assertEqual(client.get(LIST_URL).status_code, 200)
        text = client.post(
            TEXT_URL, {"source": "claude", "text": "Likes tea", "dry_run": True}, format="json"
        )
        self.assertEqual(text.status_code, 200)
        self.assertEqual(self.upload(client, "a.txt", "Likes tea", dry_run="true").status_code, 200)
        self.assertEqual(MemoryNode.objects.count(), 0)


class AccessTokenManagementTests(GatewayTestCase):
    def create(self, client=None, **body):
        return (client or self.session()).post(TOKENS_URL, {"label": "Claude", **body}, format="json")

    def test_create(self):
        response = self.create(label=" My <b>laptop</b> ", expires_in_days=30, can_write=False)
        self.assertEqual(response.status_code, 201)
        body = response.json()
        self.assertEqual(
            set(body),
            {"id", "label", "can_write", "token", "token_prefix", "created_at", "expires_at", "last_used_at"},
        )
        self.assertEqual(body["label"], "My laptop")
        self.assertFalse(body["can_write"])
        self.assertIsNone(body["last_used_at"])
        self.assertTrue(body["token"].startswith("fbm_"))
        self.assertEqual(body["token_prefix"], body["token"][:12])
        token = MemoryAccessToken.objects.get(id=body["id"])
        self.assertEqual(token.token_hash, hash_token(body["token"]))
        self.assertEqual(token.expires_at - token.created_at, timedelta(days=30))
        self.assertEqual(self.client_for(body["token"]).get(WHOAMI_URL).status_code, 200)

    def test_defaults(self):
        body = self.create().json()
        self.assertTrue(body["can_write"])
        self.assertIsNone(body["expires_at"])

    def test_invalid_bodies(self):
        for body, field in [
            ({"label": ""}, "label"),
            ({"label": "<script>x</script>"}, "label"),
            ({"label": "x" * 101}, "label"),
            ({"label": None}, "label"),
            ({"can_write": "perhaps"}, "can_write"),
            ({"expires_in_days": 0}, "expires_in_days"),
            ({"expires_in_days": 366}, "expires_in_days"),
            ({"expires_in_days": "soon"}, "expires_in_days"),
        ]:
            with self.subTest(body):
                response = self.create(**body)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(list(response.json()), [field])
        self.assertEqual(self.session().post(TOKENS_URL, [], format="json").status_code, 400)
        self.assertEqual(MemoryAccessToken.objects.count(), 0)

    def test_list_is_own_active_tokens_newest_first_without_secrets(self):
        now = timezone.now()
        old_plain, old = self.make_token(created_at=now - timedelta(days=1))
        _plain, new = self.make_token(created_at=now)
        self.make_token(revoked_at=now)
        self.make_token(expires_at=now)
        self.make_token(self.other)
        response = self.session().get(TOKENS_URL)
        results = response.json()["results"]
        self.assertEqual([r["id"] for r in results], [str(new.id), str(old.id)])
        self.assertEqual(
            set(results[0]),
            {"id", "label", "can_write", "token_prefix", "created_at", "expires_at", "last_used_at"},
        )
        self.assertNotIn(old_plain, response.content.decode())
        self.assertNotIn(old.token_hash, response.content.decode())

    def test_token_limit_counts_active_tokens_only(self):
        for _ in range(24):
            self.make_token()
        self.make_token(revoked_at=timezone.now())
        self.make_token(expires_at=timezone.now())
        self.make_token(self.other)
        self.assertEqual(self.create().status_code, 201)
        response = self.create()
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["code"], "token_limit")

    def test_revoke(self):
        plain, token = self.make_token()
        assistant = self.client_for(plain)
        self.assertEqual(assistant.get(WHOAMI_URL).status_code, 200)
        url = f"{TOKENS_URL}{token.id}/"
        self.assertEqual(self.session().delete(url).status_code, 204)
        self.assertEqual(assistant.get(WHOAMI_URL).status_code, 401)
        token.refresh_from_db()
        revoked_at = token.revoked_at
        self.assertEqual(self.session().delete(url).status_code, 204)
        token.refresh_from_db()
        self.assertEqual(token.revoked_at, revoked_at)

    def test_revoke_unknown_or_foreign_token(self):
        _plain, foreign = self.make_token(self.other)
        for token_id in (foreign.id, uuid.uuid4()):
            response = self.session().delete(f"{TOKENS_URL}{token_id}/")
            self.assertEqual(response.status_code, 404)
            self.assertEqual(response.json(), {"detail": "Not found."})
        foreign.refresh_from_db()
        self.assertIsNone(foreign.revoked_at)

    def test_access_token_revokes_itself_only(self):
        for can_write in (True, False):
            with self.subTest(can_write=can_write):
                plain, token = self.make_token(can_write=can_write)
                _plain, sibling = self.make_token()
                client = self.client_for(plain)
                self.assertEqual(client.delete(CURRENT_TOKEN_URL).status_code, 204)
                token.refresh_from_db()
                sibling.refresh_from_db()
                self.assertIsNotNone(token.revoked_at)
                self.assertIsNone(sibling.revoked_at)
                self.assertEqual(client.get(WHOAMI_URL).status_code, 401)
                self.assertEqual(client.delete(CURRENT_TOKEN_URL).status_code, 401)

    def test_current_token_needs_an_active_access_token(self):
        _plain, token = self.make_token()
        expired = self.make_token(expires_at=timezone.now())[0]
        for client in (APIClient(), self.session(), self.client_for(generate_token()), self.client_for(expired)):
            response = client.delete(CURRENT_TOKEN_URL)
            self.assertEqual(response.status_code, 401)
            self.assertEqual(response.json(), AUTH_DETAIL)
        token.refresh_from_db()
        self.assertIsNone(token.revoked_at)

    def test_password_change_ends_access(self):
        password = secrets.token_urlsafe(12)
        self.user.password_hash = make_password(password)
        self.user.save()
        plain = self.create().json()["token"]
        _plain, foreign = self.make_token(self.other)
        self.assertEqual(self.client_for(plain).get(WHOAMI_URL).status_code, 200)
        response = self.session().post(
            reverse("change_password"),
            {"current_password": password, "new_password": secrets.token_urlsafe(12)},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(self.client_for(plain).get(WHOAMI_URL).status_code, 401)
        self.assertEqual(self.session().get(TOKENS_URL).json()["results"], [])
        self.assertEqual(self.session(self.other).get(TOKENS_URL).json()["results"][0]["id"], str(foreign.id))
        self.assertEqual(self.client_for(self.create().json()["token"]).get(WHOAMI_URL).status_code, 200)

    def test_hostile_label_is_refused_before_it_is_cleaned(self):
        with mock.patch("flobrain.sanitize.clean_text", side_effect=AssertionError("cleaned")):
            self.assertEqual(self.create(label="<script>" * 1000).status_code, 400)

    def test_token_and_memory_text_are_never_logged(self):
        with self.assertLogs(level="DEBUG") as logs:
            plain = self.create().json()["token"]
            client = self.client_for(plain)
            self.import_(client, [{"content": "zanzibar secret"}, {"content": "zanzibar secret", "type": "no"}])
            client.get(SEARCH_URL, {"q": "zanzibar"})
        output = "\n".join(logs.output)
        self.assertNotIn(plain, output)
        self.assertNotIn(hash_token(plain), output)
        self.assertNotIn("zanzibar", output)

    def test_account_deletion_removes_tokens(self):
        self.make_token()
        keep = self.make_token(self.other)[1]
        self.import_(self.session(), [{"content": "Likes tea"}])
        with mock.patch("users.views.DeleteAccountSerializer") as serializer:
            serializer.return_value.is_valid.return_value = True
            response = self.session().post(reverse("delete_account"), {}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(MemoryAccessToken.objects.all()), [keep])
        self.assertFalse(MemoryImportLock.objects.exists())
        self.assertFalse(MemoryNode.objects.exists())


class ReadTests(GatewayTestCase):
    def setUp(self):
        super().setUp()
        self.reader = self.assistant()

    def search(self, query, client=None, **params):
        response = (client or self.reader).post(SEARCH_URL, {"q": query, **params}, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()["results"]

    def hidden_nodes(self):
        excluded = self.save("Green tea excluded")
        MemoryNode.objects.filter(id=excluded.id).update(is_excluded=True)
        old = self.save("Green tea superseded")
        new = self.save("Green tea current", supersedes=old.id)
        foreign = self.save("Green tea foreign", self.other)
        return [excluded, old, foreign], new

    def test_search_shape_and_text_match(self):
        node = self.save("Prefers jasmine tea", name="Drinks", importance=0.7, metadata={"source": "claude"})
        self.save("Works on compilers")
        results = self.search("jasmine")
        self.assertEqual(len(results), 1)
        score = results[0].pop("score")
        self.assertTrue(0 < score <= 1)
        self.assertEqual(
            results[0],
            {
                "id": node.id,
                "title": "Drinks",
                "type": "chunk",
                "importance": 0.7,
                "source": "claude",
                "created_at": node.created_at.isoformat(),
            },
        )

    def test_search_adds_substring_matches_after_recall(self):
        whole = self.save("The word tea")
        part = self.save("Loves teapots")
        titled = self.save("Nothing here", name="Steam engines")
        results = self.search("tea")
        self.assertEqual(results[0]["id"], whole.id)
        self.assertEqual({r["id"] for r in results[1:]}, {part.id, titled.id})
        scores = [r["score"] for r in results]
        self.assertEqual(scores, sorted(scores, reverse=True))
        self.assertEqual(len(self.search("tea", limit=2)), 2)

    def test_search_treats_wildcards_as_text(self):
        self.save("Plain words")
        self.assertEqual(self.search("%"), [])
        self.assertEqual(self.search("_"), [])

    def test_search_hides_ineligible_memories(self):
        _hidden, visible = self.hidden_nodes()
        self.assertEqual([r["id"] for r in self.search("green tea")], [visible.id])

    def test_search_survives_stale_index_rows(self):
        hidden, visible = self.hidden_nodes()
        stale = [(n.id, n.content, 0.9) for n in hidden] + [("gone", "x", 0.8), (visible.id, "x", 0.7)]
        with mock.patch("memory_gateway.services.retrieve_memories", return_value=stale):
            self.assertEqual([r["id"] for r in self.search("green tea")], [visible.id])

    def test_search_without_vector_index(self):
        node = self.save("Green tea")
        with mock.patch.object(tier_2, "get_collection", side_effect=RuntimeError("down")):
            self.assertEqual([r["id"] for r in self.search("tea")], [node.id])

    def test_search_when_recall_fails(self):
        node = self.save("Green tea")
        with mock.patch("memory_gateway.services.retrieve_memories", side_effect=RuntimeError("tea")):
            with self.assertLogs("memory_gateway.services", "WARNING") as logs:
                self.assertEqual([r["id"] for r in self.search("tea")], [node.id])
        self.assertNotIn("tea", "".join(logs.output))

    def test_search_validation(self):
        for params, field in [
            ({}, "q"),
            ({"q": "   "}, "q"),
            ({"q": "x" * 1001}, "q"),
            ({"q": "a\x00b"}, "q"),
            ({"q": ["tea"]}, "q"),
            ({"q": "tea", "limit": "many"}, "limit"),
            ({"q": "tea", "limit": True}, "limit"),
        ]:
            with self.subTest(params):
                response = self.reader.post(SEARCH_URL, params, format="json")
                self.assertEqual(response.status_code, 400)
                self.assertIsInstance(response.json()[field], list)

    def test_search_words_are_not_taken_from_the_url(self):
        """Web servers log URLs."""
        self.save("Green tea")
        self.assertEqual(self.reader.get(SEARCH_URL, {"q": "tea"}).status_code, 405)
        self.assertEqual(self.reader.post(f"{SEARCH_URL}?q=tea", {}, format="json").status_code, 400)
        self.assertEqual(self.reader.post(SEARCH_URL, [], format="json").status_code, 400)

    @override_settings(REST_FRAMEWORK={**settings.REST_FRAMEWORK, "DEFAULT_THROTTLE_RATES": {"v2_write": "1/min"}})
    def test_search_does_not_use_up_the_write_limit(self):
        for _ in range(3):
            self.search("tea")

    def test_list_paging(self):
        now = timezone.now()
        nodes = [self.save(f"Fact number {i}") for i in range(5)]
        for i, node in enumerate(nodes):
            MemoryNode.objects.filter(id=node.id).update(created_at=now - timedelta(hours=i))
        ids, offset = [], 0
        for expected_next in (2, 4, None):
            page = self.reader.get(LIST_URL, {"limit": 2, "offset": offset}).json()
            self.assertEqual(page["total"], 5)
            self.assertEqual(page["next_offset"], expected_next)
            ids += [m["id"] for m in page["results"]]
            offset = expected_next
        self.assertEqual(ids, [n.id for n in nodes])
        self.assertEqual(
            set(page["results"][0]), {"id", "title", "type", "importance", "source", "created_at"}
        )
        exact = self.reader.get(LIST_URL, {"limit": 5}).json()
        self.assertIsNone(exact["next_offset"])
        past = self.reader.get(LIST_URL, {"offset": 10**30}).json()
        self.assertEqual((past["results"], past["next_offset"]), ([], None))

    def test_list_hides_ineligible_memories(self):
        _hidden, visible = self.hidden_nodes()
        page = self.reader.get(LIST_URL).json()
        self.assertEqual([m["id"] for m in page["results"]], [visible.id])
        self.assertEqual(page["total"], 1)

    def test_list_source_filter(self):
        claude = self.save("From claude", metadata={"source": "claude"})
        self.save("From chatgpt", metadata={"source": "chatgpt"})
        self.save("From nowhere")
        page = self.reader.get(LIST_URL, {"source": "claude"}).json()
        self.assertEqual([m["id"] for m in page["results"]], [claude.id])
        self.assertEqual(page["total"], 1)

    def test_unusable_stored_source_reads_as_null(self):
        self.save("One", metadata={"source": {"a": 1}})
        self.save("Two", metadata={"source": "Not A Source"})
        for memory in self.reader.get(LIST_URL).json()["results"]:
            self.assertIsNone(memory["source"])

    def test_list_validation(self):
        for params in ({"limit": "x"}, {"offset": "x"}, {"source": "Not Valid"}, {"source": "a\n"}):
            with self.subTest(params):
                response = self.reader.get(LIST_URL, params)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(list(response.json()), list(params))

    def test_fetch(self):
        node = self.save("Full text here", name="Title", importance=0.6)
        body = self.reader.get(detail_url(node.id)).json()
        node.refresh_from_db()
        self.assertEqual(body["content"], "Full text here")
        self.assertEqual(body["updated_at"], node.updated_at.isoformat())
        self.assertEqual((body["title"], body["importance"], body["source"]), ("Title", 0.6, None))

    def test_importance_is_capped_at_one(self):
        node = self.save("Reinforced", importance=1.0)
        self.save("Reinforced")
        self.assertEqual(self.reader.get(detail_url(node.id)).json()["importance"], 1.0)

    def test_fetch_ineligible_answers_like_unknown(self):
        hidden, _visible = self.hidden_nodes()
        for memory_id in ["unknown", "%00", *(node.id for node in hidden)]:
            with self.subTest(memory_id):
                url = LIST_URL + memory_id + "/" if memory_id == "%00" else detail_url(memory_id)
                response = self.reader.get(url)
                self.assertEqual(response.status_code, 404)
                self.assertEqual(response.json(), {"detail": "Not found."})

    def test_fetch_archived_text(self):
        node = self.save("Archived words")
        MemoryNode.objects.filter(id=node.id).update(content="", metadata={"vault_uri": "s3://b/k"})
        target = "memory_gateway.services.retrieve_from_cold_storage"
        with mock.patch(target, return_value={"metadata": {"raw_text": "Archived words"}}) as restore:
            self.assertEqual(self.reader.get(detail_url(node.id)).json()["content"], "Archived words")
        restore.assert_called_once_with("s3://b/k")
        with mock.patch(target, return_value={}):
            response = self.reader.get(detail_url(node.id))
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["code"], "archive_unavailable")

    def test_owner_isolation(self):
        mine, theirs = self.save("My green tea"), self.save("Their green tea", self.other)
        for client, own in ((self.reader, mine), (self.assistant(self.other), theirs)):
            self.assertEqual([r["id"] for r in self.search("green tea", client)], [own.id])
            self.assertEqual([m["id"] for m in client.get(LIST_URL).json()["results"]], [own.id])

    def test_unexpected_error_is_generic_and_not_logged_verbatim(self):
        with mock.patch("memory_gateway.views.list_memories", side_effect=RuntimeError("private words")):
            with self.assertLogs("memory_gateway.views", "ERROR") as logs:
                response = self.reader.get(LIST_URL)
        self.assertEqual(response.status_code, 500)
        self.assertEqual(list(response.json()), ["detail"])
        self.assertNotIn("private words", response.content.decode() + "".join(logs.output))


class ImportTests(GatewayTestCase):
    def setUp(self):
        super().setUp()
        self.writer = self.assistant()

    def test_import_saves_through_the_normal_path(self):
        response = self.import_(
            self.writer,
            [
                {"content": " Likes tea ", "title": "Drinks", "type": "summary", "importance": 0.8},
                {"content": "Lives by the sea", "title": None},
            ],
            via="mcp",
        )
        self.assertEqual(response.status_code, 200)
        report = response.json()
        self.assertEqual(
            {k: v for k, v in report.items() if k != "batch_id"},
            {"received": 2, "created": 2, "duplicates": 0, "rejected": []},
        )
        node = MemoryNode.objects.get(content="Likes tea")
        self.assertEqual(
            (node.owner_id, node.name, node.memory_type, node.relevance, node.index_status),
            (str(self.user.id), "Drinks", "summary", 0.8, "indexed"),
        )
        self.assertEqual(node.metadata["source"], "claude")
        self.assertEqual(node.metadata["imported_via"], "mcp")
        self.assertEqual(node.metadata["import_batch"], report["batch_id"])
        self.assertIn("imported_at", node.metadata)
        self.assertNotIn("section", node.metadata)
        plain = MemoryNode.objects.get(content="Lives by the sea")
        self.assertEqual((plain.name, plain.memory_type, plain.relevance), ("Lives by the sea", "chunk", 0.5))
        self.assertEqual(plain.metadata["import_batch"], report["batch_id"])

    def test_via_defaults_to_api_and_jwt_can_import(self):
        self.import_(self.session(), [{"content": "Likes tea"}])
        self.assertEqual(MemoryNode.objects.get().metadata["imported_via"], "api")

    def test_bad_requests_save_nothing(self):
        good = [{"content": "Likes tea"}]
        for body, field in [
            ({"memories": good}, "source"),
            ({"source": "Bad Source", "memories": good}, "source"),
            ({"source": "x" * 33, "memories": good}, "source"),
            ({"source": "-x", "memories": good}, "source"),
            ({"source": 5, "memories": good}, "source"),
            ({"source": "claude"}, "memories"),
            ({"source": "claude", "memories": "text"}, "memories"),
            ({"source": "claude", "memories": {"content": "x"}}, "memories"),
            ({"source": "claude", "memories": []}, "memories"),
            ({"source": "claude", "memories": good * 101}, "memories"),
            ({"source": "claude", "memories": good, "via": "SECRETVIA"}, "via"),
        ]:
            with self.subTest(field=field, body=str(body)[:60]):
                response = self.writer.post(IMPORT_URL, body, format="json")
                self.assertEqual(response.status_code, 400)
                self.assertEqual(list(response.json()), [field])
                self.assertNotIn("SECRETVIA", response.content.decode())
        self.assertEqual(self.writer.post(IMPORT_URL, [1], format="json").status_code, 400)
        self.assertEqual(MemoryNode.objects.count(), 0)

    def test_malformed_body(self):
        response = self.writer.post(IMPORT_URL, "{oops", content_type="application/json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json(), {"detail": "The request body could not be read."})
        response = self.writer.post(IMPORT_URL, "x", content_type="text/SECRET")
        self.assertEqual(response.status_code, 415)
        self.assertNotIn("SECRET", response.content.decode())

    def test_oversized_body(self):
        body = b'{"source": "' + b"x" * (3 * 1024 * 1024) + b'"}'
        for url in (IMPORT_URL, TEXT_URL, SEARCH_URL):
            with self.subTest(url), mock.patch("json.load", side_effect=AssertionError("parsed")):
                response = self.writer.post(url, body, content_type="application/json")
            self.assertEqual(response.status_code, 413)
            self.assertEqual(response.json(), {"detail": "The request body is too large."})

    def test_hundred_items_are_accepted(self):
        items = [{"content": f"Item {i}"} for i in range(100)]
        report = self.import_(self.writer, items).json()
        self.assertEqual((report["received"], report["created"]), (100, 100))

    def test_bad_items_are_rejected_one_by_one(self):
        bad = [
            None,
            "PRIVATE",
            {},
            {"content": "   "},
            {"content": 42},
            {"content": "PRIVATE" * 2000},
            {"content": "PRIVATE \ud83d"},
            {"content": "PRIVATE \x00"},
            {"content": "PRIVATE a", "type": "PRIVATE"},
            {"content": "PRIVATE b", "title": "PRIVATE" * 50},
            {"content": "PRIVATE c", "importance": 1.1},
            {"content": "PRIVATE d", "importance": "nan"},
            {"content": "PRIVATE e", "importance": True},
            {"content": "PRIVATE f", "importance": 10**400},
        ]
        body = json.dumps({"source": "claude", "memories": [*bad, {"content": "Good one"}]})
        response = self.writer.post(IMPORT_URL, body, content_type="application/json")
        self.assertEqual(response.status_code, 200, response.content)
        report = response.json()
        self.assertEqual((report["received"], report["created"]), (len(bad) + 1, 1))
        self.assertEqual([r["index"] for r in report["rejected"]], list(range(len(bad))))
        self.assertTrue(all(r["reason"] for r in report["rejected"]))
        self.assertNotIn("PRIVATE", response.content.decode())
        self.assertEqual(self.contents(), ["Good one"])

    def test_duplicates_leave_the_stored_memory_untouched(self):
        node = self.save("Likes tea", importance=0.4)
        excluded = self.save("Hidden fact")
        MemoryNode.objects.filter(id=excluded.id).update(is_excluded=True)
        before = list(MemoryNode.objects.order_by("id").values())
        report = self.import_(
            self.writer,
            [{"content": "  likes   TEA", "title": "New", "importance": 1}, {"content": "Hidden fact"}],
        ).json()
        self.assertEqual((report["created"], report["duplicates"]), (0, 2))
        self.assertEqual(list(MemoryNode.objects.order_by("id").values()), before)
        self.assertEqual(MemoryNode.objects.get(id=node.id).relevance, 0.4)

    def test_duplicates_in_one_batch(self):
        report = self.import_(
            self.writer, [{"content": "Likes tea", "title": "First"}, {"content": "LIKES tea", "title": "Second"}]
        ).json()
        self.assertEqual((report["created"], report["duplicates"]), (1, 1))
        node = MemoryNode.objects.get()
        self.assertEqual((node.name, node.relevance), ("First", 0.5))

    def test_superseded_and_foreign_text_is_not_a_duplicate(self):
        old = self.save("Likes tea")
        self.save("Likes coffee", supersedes=old.id)
        self.save("Lives by the sea", self.other)
        report = self.import_(
            self.writer, [{"content": "Likes tea"}, {"content": "Lives by the sea"}]
        ).json()
        self.assertEqual((report["created"], report["duplicates"]), (2, 0))
        self.assertEqual(self.contents(self.other), ["Lives by the sea"])

    def test_text_saved_by_a_parallel_import_is_a_duplicate(self):
        """The check is repeated under the lock, after the batch's first look."""
        from memory_gateway import services

        real, calls = services._live_hashes, []

        def racing(owner_id, hashes):
            result = real(owner_id, hashes)
            if not calls:
                self.save("Likes tea", importance=0.4)
            calls.append(1)
            return result

        with mock.patch.object(services, "_live_hashes", side_effect=racing):
            report = self.import_(self.writer, [{"content": "Likes tea"}]).json()
        self.assertEqual((report["created"], report["duplicates"]), (0, 1))
        self.assertEqual(MemoryNode.objects.get().relevance, 0.4)

    def test_one_failed_save_does_not_stop_the_rest(self):
        real = save_memory

        def flaky(owner_id, data):
            if data["content"] == "Second PRIVATE":
                raise RuntimeError("Second PRIVATE")
            return real(owner_id, data)

        items = [{"content": c} for c in ("First", "Second PRIVATE", "Third")]
        with mock.patch("memory_gateway.services.save_memory", side_effect=flaky):
            with self.assertLogs("memory_gateway.services", "ERROR") as logs:
                report = self.import_(self.writer, items).json()
        self.assertEqual(report["created"], 2)
        self.assertEqual([r["index"] for r in report["rejected"]], [1])
        self.assertNotIn("PRIVATE", str(report) + "".join(logs.output))
        self.assertEqual(self.contents(), ["First", "Third"])

    def test_account_deleted_during_import(self):
        real = MemoryImportLock.objects.get_or_create

        def then_delete(**kwargs):
            real(**kwargs)
            self.user.delete()

        with mock.patch.object(MemoryImportLock.objects, "get_or_create", side_effect=then_delete):
            response = self.import_(self.writer, [{"content": "Likes tea"}])
        self.assertEqual(response.status_code, 401)
        self.assertEqual(MemoryNode.objects.count(), 0)

    def test_write_limit_is_shared_by_a_users_credentials(self):
        clients = [self.writer, self.assistant(), self.session()]
        with mock.patch("memory_gateway.auth.GatewayThrottle.get_rate", return_value="2/min"):
            codes = [self.import_(c, [{"content": "Likes tea"}]).status_code for c in clients]
            other = self.import_(self.assistant(self.other), [{"content": "Likes tea"}])
        self.assertEqual(codes, [200, 200, 429])
        self.assertEqual(other.status_code, 200)


class TextParsingTests(SimpleTestCase):
    def parse(self, text):
        items, truncated = parse_text(text)
        self.assertFalse(truncated)
        return [item.data["content"] for item in items]

    def test_numbered_and_bulleted_entries(self):
        text = "1. First\n2) Second\n- Third\n* Fourth\n\u2022 Fifth\n  - Nested"
        self.assertEqual(self.parse(text), ["First", "Second", "Third", "Fourth", "Fifth", "Nested"])

    def test_things_that_are_not_entries(self):
        self.assertEqual(self.parse("1.5 litres a day"), ["1.5 litres a day"])
        self.assertEqual(self.parse("-5 degrees"), ["-5 degrees"])
        self.assertEqual(self.parse("- Moved in\n2024. Then left"), ["Moved in\n2024. Then left"])

    def test_continuation_lines(self):
        self.assertEqual(
            self.parse("1. First\n   more\n\n   after a gap\nplain\n2. Second"),
            ["First\nmore\nafter a gap\nplain", "Second"],
        )
        self.assertEqual(self.parse("1.\n   Below the number"), ["Below the number"])

    def test_paragraphs_when_there_are_no_entries(self):
        self.assertEqual(self.parse("One\nstill one\n\n \nTwo\r\n\r\nThree"), ["One\nstill one", "Two", "Three"])

    def test_text_before_the_first_entry_is_not_an_item(self):
        self.assertEqual(self.parse("Here is the list:\n\n- Likes tea"), ["Likes tea"])

    def test_code_fence_is_unwrapped(self):
        self.assertEqual(self.parse("```text\n1. First\n2. Second\n```"), ["First", "Second"])
        self.assertEqual(self.parse("~~~\nOne\n~~~\n\nTwo"), ["One", "Two"])

    def test_headings_become_sections(self):
        items, _ = parse_text("- Zero\n# **Work** #\n- One\n- Two\n## Home\n- Three\n#\n- Four\n#tag line")
        self.assertEqual(
            [(i.data["content"], i.section) for i in items],
            [("Zero", None), ("One", "Work"), ("Two", "Work"), ("Three", "Home"), ("Four\n#tag line", None)],
        )
        items, _ = parse_text("# Work\nBuilds tools\n# Home\nHas a cat")
        self.assertEqual([(i.data["content"], i.section) for i in items], [("Builds tools", "Work"), ("Has a cat", "Home")])

    def test_emphasis_around_an_item(self):
        text = "- **Bold**\n- _Soft_\n- ***Both***\n- **A** and **B**\n- **Name**: value\n- 2 * 3 * 4"
        self.assertEqual(
            self.parse(text), ["Bold", "Soft", "Both", "**A** and **B**", "**Name**: value", "2 * 3 * 4"]
        )

    def test_short_items_and_rules_are_dropped(self):
        self.assertEqual(self.parse("- ab\n- abc\n---\n- **x**\n* * *\n-"), ["abc"])
        self.assertEqual(self.parse("One\n---\nTwo"), ["One", "Two"])

    def test_item_limit(self):
        text = "\n".join(f"- item {i}" for i in range(501))
        items, truncated = parse_text(text)
        self.assertEqual((len(items), truncated), (500, True))
        items, truncated = parse_text(text.rsplit("\n", 1)[0])
        self.assertEqual((len(items), truncated), (500, False))

    def test_hostile_text_is_linear(self):
        for text in ("*" * 300_000, "-" + " " * 300_000 + "x", "#" * 300_000, "_ " * 150_000, "\n" * 300_000):
            parse_text(text)


class ImportTextTests(GatewayTestCase):
    def post(self, text, client=None, **body):
        return (client or self.assistant()).post(
            TEXT_URL, {"source": "chatgpt", "text": text, **body}, format="json"
        )

    def test_import(self):
        self.save("Likes tea")
        report = self.post("# Drinks\n1. Likes tea\n2. Hates soda\n3. " + "x" * 10001).json()
        self.assertEqual(
            {k: report[k] for k in ("received", "created", "duplicates", "parsed", "truncated")},
            {"received": 3, "created": 1, "duplicates": 1, "parsed": 3, "truncated": False},
        )
        self.assertEqual([r["index"] for r in report["rejected"]], [2])
        node = MemoryNode.objects.get(content="Hates soda")
        self.assertEqual(node.metadata["section"], "Drinks")
        self.assertEqual(node.metadata["imported_via"], "paste")
        self.assertEqual(node.metadata["source"], "chatgpt")

    def test_dry_run_saves_nothing(self):
        body = self.post("1. Likes tea\n2. " + "x" * 10001 + "\n3. Hates soda", dry_run=True).json()
        item = {"title": None, "type": "chunk", "importance": 0.5}
        self.assertEqual(
            body["items"], [{"content": "Likes tea", **item}, {"content": "Hates soda", **item}]
        )
        self.assertEqual((body["count"], body["truncated"]), (2, False))
        self.assertEqual([r["index"] for r in body["rejected"]], [1])
        self.assertEqual(MemoryNode.objects.count(), 0)
        self.assertFalse(MemoryImportLock.objects.exists())

    def test_truncation_is_reported(self):
        text = "\n".join(f"- item {i}" for i in range(501))
        body = self.post(text, dry_run=True).json()
        self.assertEqual((body["count"], body["truncated"]), (500, True))

    def test_validation(self):
        for body, field in [
            ({"text": "  "}, "text"),
            ({"text": "x" * 200_001}, "text"),
            ({"text": ["x"]}, "text"),
            ({"text": "fine", "source": "Bad!"}, "source"),
            ({"text": "fine", "dry_run": "perhaps"}, "dry_run"),
        ]:
            with self.subTest(field):
                response = self.post(**body)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(list(response.json()), [field])

    def test_text_without_items(self):
        report = self.post("ab").json()
        self.assertEqual((report["parsed"], report["created"]), (0, 0))


class ImportFileTests(GatewayTestCase):
    CONVERSATIONS = json.dumps([{"title": "Chat", "mapping": {"a": {}}}])

    def setUp(self):
        super().setUp()
        self.writer = self.assistant()

    def assert_refused(self, name, content, **fields):
        response = self.upload(self.writer, name, content, **fields)
        self.assertEqual(response.status_code, 400, response.content)
        self.assertEqual(list(response.json()), ["file"])
        self.assertEqual(MemoryNode.objects.count(), 0)
        return response.json()["file"][0]

    def test_text_and_markdown(self):
        report = self.upload(self.writer, "Notes.MD", "\ufeff# Drinks\n- Likes tea\n- Hates soda").json()
        self.assertEqual((report["created"], report["parsed"], report["truncated"]), (2, 2, False))
        self.assertEqual(report["files"], [{"name": "Notes.MD", "items": 2}])
        self.assertEqual(report["skipped"], [])
        node = MemoryNode.objects.get(content="Likes tea")
        self.assertEqual((node.metadata["imported_via"], node.metadata["section"]), ("file", "Drinks"))
        report = self.upload(self.writer, "b.txt", "Lives by the s\u00e9a".encode("utf-16")).json()
        self.assertEqual(report["created"], 1)

    def test_json_shapes(self):
        shapes = [
            ["Fact A", "Fact B"],
            [{"content": "Fact A", "title": "T", "type": "summary", "importance": 0.9}, {"text": "Fact B"}],
            {"memories": [{"memory": "Fact A"}, "Fact B"]},
        ]
        for shape in shapes:
            with self.subTest(shape):
                body = self.upload(self.writer, "m.json", json.dumps(shape), dry_run="true").json()
                self.assertEqual([i["content"] for i in body["items"]], ["Fact A", "Fact B"])
                self.assertEqual(body["files"], [{"name": "m.json", "items": 2}])
        self.upload(self.writer, "m.json", json.dumps(shapes[1]))
        node = MemoryNode.objects.get(content="Fact A")
        self.assertEqual((node.name, node.memory_type, node.relevance), ("T", "summary", 0.9))

    def test_json_bad_items_are_rejected_one_by_one(self):
        report = self.upload(self.writer, "m.json", '["Fact A", 7, {"title": "x"}, {"content": "B", "importance": NaN}]').json()
        self.assertEqual((report["created"], [r["index"] for r in report["rejected"]]), (1, [1, 2, 3]))

    def test_json_without_memories_is_skipped(self):
        for value in ({"a": 1}, [], [{"email": "x"}], 5, {"memories": "x"}):
            with self.subTest(value):
                report = self.upload(self.writer, "m.json", json.dumps(value)).json()
                self.assertEqual((report["parsed"], report["files"], len(report["skipped"])), (0, [], 1))

    def test_chat_history_is_reported_not_imported(self):
        claude = json.dumps([{"uuid": "1", "name": "Chat", "chat_messages": []}])
        wrapped = json.dumps({"conversations": [{"title": "Chat", "messages": []}]})
        for content in (self.CONVERSATIONS, claude, wrapped):
            report = self.upload(self.writer, "conversations.json", content).json()
            self.assertEqual((report["parsed"], report["files"]), (0, []))
            self.assertEqual(report["skipped"][0]["name"], "conversations.json")
            self.assertIn("Chat history", report["skipped"][0]["reason"])
        self.assertEqual(MemoryNode.objects.count(), 0)

    def test_refused_files(self):
        self.assert_refused("a.pdf", "text")
        self.assert_refused("noextension", "text")
        self.assert_refused("a.txt", b"caf\xe9 au lait")
        self.assert_refused("a.txt", b"PNG\x00\x01")
        self.assert_refused("a.json", "{oops PRIVATE")
        self.assert_refused("a.json", "[" * 200_000)
        self.assert_refused("a.zip", "not a zip")
        self.assert_refused("a.zip", make_zip([("a.txt", "Likes tea")])[:-30])
        self.assert_refused("a.txt", "")

    def test_missing_file_and_bad_fields(self):
        response = self.writer.post(FILE_URL, {"source": "claude"}, format="multipart")
        self.assertEqual((response.status_code, list(response.json())), (400, ["file"]))
        response = self.writer.post(FILE_URL, {"source": "claude", "file": "text"}, format="multipart")
        self.assertEqual((response.status_code, list(response.json())), (400, ["file"]))
        response = self.upload(self.writer, "a.txt", "Likes tea", source="Bad!")
        self.assertEqual((response.status_code, list(response.json())), (400, ["source"]))
        response = self.writer.post(FILE_URL, {"source": "claude"}, format="json")
        self.assertEqual(response.status_code, 415)
        response = self.writer.post(FILE_URL, b"junk", content_type="multipart/form-data")
        self.assertEqual((response.status_code, list(response.json())), (400, ["detail"]))

    @override_settings(MEMORY_IMPORT_MAX_BYTES=1000)
    def test_size_limit(self):
        self.assertEqual(self.upload(self.writer, "a.txt", "x" * 1000, dry_run="true").status_code, 200)
        self.assertIn("limit", self.assert_refused("a.txt", "x" * 1001))
        # Refused from the declared length, before the body is parsed.
        with mock.patch("memory_gateway.views.ImportFileSerializer") as serializer:
            self.assert_refused("a.txt", "x" * 100_000)
        serializer.assert_not_called()

    def test_large_upload_never_reaches_disk(self):
        text = "- Likes tea\n" + " " * (3 * 1024 * 1024)
        with mock.patch("tempfile.NamedTemporaryFile", side_effect=AssertionError("wrote to disk")):
            with mock.patch(
                "django.core.files.uploadhandler.TemporaryUploadedFile", side_effect=AssertionError("wrote to disk")
            ):
                response = self.upload(self.writer, "a.txt", text)
        self.assertEqual(response.json()["created"], 1)

    def test_zip(self):
        inner = make_zip([("x.md", "- Nested")])
        data = make_zip(
            [
                ("memory/", ""),
                ("memory/work.md", "# Work\n- Builds tools"),
                ("../../etc/<b>home</b>.txt", "Has a cat"),
                ("facts.json", '["Likes tea"]'),
                ("conversations.json", self.CONVERSATIONS),
                ("inner.zip", inner),
                ("photo.png", b"\x89PNG"),
                ("__MACOSX/._work.md", "junk"),
                ("broken.json", "{"),
                ("latin.txt", b"caf\xe9"),
            ]
        )
        report = self.upload(self.writer, "export.zip", data).json()
        self.assertEqual(self.contents(), ["Builds tools", "Has a cat", "Likes tea"])
        self.assertEqual(
            report["files"],
            [
                {"name": "memory/work.md", "items": 1},
                {"name": "etc/home.txt", "items": 1},
                {"name": "facts.json", "items": 1},
            ],
        )
        self.assertEqual(
            [s["name"] for s in report["skipped"]],
            ["conversations.json", "inner.zip", "photo.png", "__MACOSX/._work.md", "broken.json", "latin.txt"],
        )
        self.assertTrue(all(s["reason"] for s in report["skipped"]))

    def test_zip_entry_limit(self):
        entries = [(f"{i}.png", "") for i in range(200)]
        self.assertEqual(self.upload(self.writer, "a.zip", make_zip(entries), dry_run="true").status_code, 200)
        self.assertIn("200", self.assert_refused("a.zip", make_zip([*entries, ("x.png", "")])))
        with mock.patch.object(importers.zipfile, "ZipFile", side_effect=AssertionError("directory was read")):
            self.assert_refused("a.zip", b"PK\x01\x02" * 6000)

    def test_zip_bomb(self):
        bomb = make_zip([("a.txt", b"0" * (21 * 1024 * 1024))])
        self.assertLess(len(bomb), 100_000)
        self.assertIn("20 MB", self.assert_refused("a.zip", bomb))
        spread = make_zip([(f"{i}.txt", b"0" * (3 * 1024 * 1024)) for i in range(7)])
        self.assertIn("20 MB", self.assert_refused("a.zip", spread))

    def test_small_zip_with_millions_of_lines_or_values(self):
        size = 6_000_000
        for name, content in (
            ("a.txt", b"\n" * size), ("a.md", b"a\r" * (size // 2)), ("a.json", b"[" + b"[]," * (size // 3) + b"1]")
        ):
            with self.subTest(name), mock.patch.object(importers, "_decode", side_effect=AssertionError("was read")):
                report = self.upload(self.writer, "a.zip", make_zip([(name, content)])).json()
            self.assertEqual((report["parsed"], [s["name"] for s in report["skipped"]]), (0, [name]))
        # The allowance is for the whole upload, not for each file.
        many = make_zip([(f"{i}.txt", b"\n" * 200_000) for i in range(5)])
        report = self.upload(self.writer, "a.zip", many, dry_run="true").json()
        self.assertEqual((len(report["files"]), len(report["skipped"])), (2, 3))

    def test_hostile_file_name_is_cut_before_it_is_cleaned(self):
        with mock.patch.object(importers, "clean_text", wraps=importers.clean_text) as clean:
            name = importers.display_name("<script>/" * 8000 + "x" * 1000 + "/notes.txt")
        self.assertLessEqual(len(clean.call_args.args[0]), 1000)
        self.assertTrue(name.endswith("notes.txt"))

    def test_text_limit_of_one_upload(self):
        entry = "- " + "x" * 9_990
        many = "\n".join(f"{entry}{i:03}" for i in range(80))
        too_long = json.dumps(["y" * 10_001] * 20)
        data = make_zip([("long.json", too_long), ("a.md", many), ("b.md", many), ("c.md", "- Last")])
        body = self.upload(self.writer, "a.zip", data, dry_run="true").json()
        self.assertEqual([f["items"] for f in body["files"]], [20, 80, 20])
        self.assertEqual((body["count"], len(body["rejected"]), body["truncated"]), (100, 20, True))
        self.assertEqual([s["name"] for s in body["skipped"]], ["c.md"])

    def test_zip_with_a_false_declared_size(self):
        content = b"0" * (21 * 1024 * 1024)
        size = len(content).to_bytes(4, "little")
        data = make_zip([("a.txt", content)]).replace(size, (10).to_bytes(4, "little"))
        report = self.upload(self.writer, "a.zip", data).json()
        self.assertEqual((report["parsed"], report["skipped"][0]["reason"]), (0, "The file is damaged."))

    def test_zip_damaged_encrypted_and_unsupported_entries(self):
        stored = make_zip([("a.txt", "Likes tea")], zipfile.ZIP_STORED)
        report = self.upload(self.writer, "a.zip", stored.replace(b"Likes tea", b"Likes tee")).json()
        self.assertEqual(report["skipped"], [{"name": "a.txt", "reason": "The file is damaged."}])
        # Bit 0 of the flags in the directory record marks an encrypted entry.
        position = stored.index(b"PK\x01\x02") + 8
        locked = stored[:position] + b"\x01" + stored[position + 1:]
        report = self.upload(self.writer, "a.zip", locked).json()
        self.assertIn("Password", report["skipped"][0]["reason"])
        report = self.upload(self.writer, "a.zip", make_zip([("a.txt", "x")], zipfile.ZIP_BZIP2)).json()
        self.assertIn("compression", report["skipped"][0]["reason"])
        self.assertEqual(MemoryNode.objects.count(), 0)

    def test_item_limit_across_files(self):
        many = "\n".join(f"- item {i}" for i in range(300))
        data = make_zip([("a.md", many), ("b.md", many), ("c.md", "- Last")])
        body = self.upload(self.writer, "a.zip", data, dry_run="true").json()
        self.assertEqual((body["count"], body["truncated"]), (500, True))
        self.assertEqual([f["items"] for f in body["files"]], [300, 200])
        self.assertEqual([s["name"] for s in body["skipped"]], ["c.md"])
        self.assertEqual(MemoryNode.objects.count(), 0)

    def test_same_file_twice_adds_nothing(self):
        self.upload(self.writer, "a.txt", "- Likes tea\n- Hates soda")
        before = list(MemoryNode.objects.order_by("id").values())
        report = self.upload(self.writer, "a.txt", "- Likes tea\n- Hates soda").json()
        self.assertEqual((report["created"], report["duplicates"]), (0, 2))
        self.assertEqual(list(MemoryNode.objects.order_by("id").values()), before)
        self.assertEqual(
            set(MemoryNode.objects.values_list("content_hash", flat=True)),
            {content_hash_for("Likes tea"), content_hash_for("Hates soda")},
        )
