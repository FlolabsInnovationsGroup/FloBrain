from django.test import SimpleTestCase
from rest_framework import serializers

from flobrain.sanitize import PlainTextField, SafeURLField, clean_text


class CleanTextTests(SimpleTestCase):
    def test_strips_script_blocks_with_their_content(self):
        self.assertEqual(clean_text("Hi<script>alert(1)</script> there"), "Hi there")

    def test_strips_event_handler_tags(self):
        self.assertEqual(clean_text('<img src=x onerror="alert(1)">Team'), "Team")
        self.assertEqual(clean_text("<svg onload=alert(1)>x</svg>"), "x")

    def test_encoded_markup_cannot_be_smuggled(self):
        self.assertEqual(clean_text("&lt;script&gt;alert(1)&lt;/script&gt;ok"), "ok")
        self.assertNotIn("<", clean_text("&amp;lt;img src=x onerror=alert(1)&amp;gt;"))

    def test_removes_control_and_bidi_characters(self):
        self.assertEqual(clean_text("a\x00b\x07c‮d"), "abcd")

    def test_keeps_plain_text_and_newlines(self):
        self.assertEqual(clean_text("line 1\nline 2 & 3 > 2"), "line 1\nline 2 & 3 > 2")

    def test_single_line_collapses_whitespace(self):
        self.assertEqual(clean_text("  a \n\t b ", multiline=False), "a b")


class FieldTests(SimpleTestCase):
    def test_plain_text_field_rejects_markup_only_value(self):
        field = PlainTextField(max_length=10)
        with self.assertRaises(serializers.ValidationError):
            field.run_validation("<script>x</script>")

    def test_plain_text_field_rejects_non_strings(self):
        field = PlainTextField()
        for value in ({"a": 1}, ["x"], True):
            with self.assertRaises(serializers.ValidationError):
                field.run_validation(value)

    def test_safe_url_field(self):
        field = SafeURLField()
        self.assertEqual(field.run_validation("https://example.com/a?b=1"), "https://example.com/a?b=1")
        for bad in ("javascript:alert(1)", "data:text/html,<b>x</b>", "//evil.com/x",
                    "ftp://example.com/x", "/relative", "https://exa mple.com"):
            with self.assertRaises(serializers.ValidationError, msg=bad):
                field.run_validation(bad)
