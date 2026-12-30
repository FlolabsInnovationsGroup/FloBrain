"""Doc editor HTML is cleaned to an allow-list on the server (second layer
behind the website's sanitizeDocHtml)."""
from django.test import SimpleTestCase, TestCase
from rest_framework.test import APIClient

from calendar_app.models import Todo
from docs.models import Document
from flobrain.sanitize import RichHTMLField, clean_rich_html
from users.jwt_utils import make_access_token
from users.models import User


class CleanRichHtmlTests(SimpleTestCase):
    def test_keeps_editor_formatting(self):
        html = "<h1>Title</h1><p><b>bold</b> <i>it</i> <u>u</u></p><ul><li>one</li></ul><br>"
        self.assertEqual(clean_rich_html(html), html)

    def test_removes_scripts_with_their_content(self):
        out = clean_rich_html("<p>hi</p><script>alert(1)</script><style>p{}</style>")
        self.assertEqual(out, "<p>hi</p>")

    def test_removes_event_handlers_and_dangerous_tags(self):
        out = clean_rich_html(
            '<p onclick="x()">a</p><img src=x onerror=alert(1)>'
            '<a href="javascript:alert(1)">link</a><iframe src="https://e.com"></iframe>'
            '<svg onload=alert(1)><circle/></svg>'
        )
        self.assertEqual(out, "<p>a</p>link")
        for bad in ("onclick", "onerror", "javascript", "<img", "<a ", "iframe", "svg"):
            self.assertNotIn(bad, out)

    def test_only_text_align_style_survives(self):
        self.assertEqual(
            clean_rich_html('<p style="text-align: CENTER;">x</p>'),
            '<p style="text-align: center">x</p>',
        )
        self.assertEqual(
            clean_rich_html('<p style="text-align: center; background: url(javascript:x)">x</p>'),
            "<p>x</p>",
        )
        self.assertEqual(clean_rich_html('<p style="color: red">x</p>'), "<p>x</p>")

    def test_keeps_text_of_unknown_tags_and_escapes_text(self):
        self.assertEqual(clean_rich_html("<table><tr><td>cell</td></tr></table>"), "cell")
        self.assertEqual(clean_rich_html("a < b & c"), "a &lt; b &amp; c")

    def test_removes_comments_and_control_characters(self):
        self.assertEqual(clean_rich_html("<p>a<!-- x -->\x00b\u202e</p>"), "<p>ab</p>")

    def test_field_rejects_non_strings_and_rechecks_length(self):
        field = RichHTMLField(max_length=10)
        with self.assertRaises(Exception):
            field.run_validation(["<p>x</p>"])
        self.assertEqual(field.run_validation("<p>" + "a" * 3 + "</p><script>long</script>"), "<p>aaa</p>")


class ApiCleaningTests(TestCase):
    def setUp(self):
        self.user = User.objects.create(email="doc@example.com", username="Doc", password_hash="x")
        self.client = APIClient()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {make_access_token(str(self.user.id))}")

    def test_doc_create_cleans_title_and_content(self):
        response = self.client.post(
            "/api/docs/",
            {"title": "Plan <script>alert(1)</script>", "content": '<p style="text-align: right">ok</p><img src=x onerror=alert(2)>'},
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        doc = Document.objects.get()
        self.assertEqual(doc.title, "Plan")
        self.assertEqual(doc.content, '<p style="text-align: right">ok</p>')

    def test_doc_blank_title_gets_default(self):
        response = self.client.post("/api/docs/", {"title": "<b></b>", "content": ""}, format="json")
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(Document.objects.get().title, "Untitled Document")

    def test_doc_update_cleans_content(self):
        doc = Document.objects.create(owner=self.user, title="T", content="")
        response = self.client.patch(
            f"/api/docs/{doc.id}/", {"content": "<p>x</p><script>bad()</script>"}, format="json"
        )
        self.assertEqual(response.status_code, 200, response.content)
        doc.refresh_from_db()
        self.assertEqual(doc.content, "<p>x</p>")

    def test_todo_title_is_plain_text(self):
        response = self.client.post(
            "/api/calendar/todos/", {"title": "Buy <img src=x onerror=alert(1)>milk"}, format="json"
        )
        self.assertEqual(response.status_code, 201, response.content)
        todo = Todo.objects.get()
        self.assertEqual(todo.title, "Buy milk")
        response = self.client.patch(
            f"/api/calendar/todos/{todo.id}/", {"title": "<script>x</script>"}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        todo.refresh_from_db()
        self.assertEqual(todo.title, "Buy milk")


class MongoTimeoutTests(SimpleTestCase):
    def test_client_fails_fast(self):
        from memory.mongo_client import client

        options = client.options
        self.assertLessEqual(options.server_selection_timeout, 2)
        self.assertLessEqual(options.pool_options.connect_timeout, 2)
        self.assertIsNotNone(options.pool_options.socket_timeout)
