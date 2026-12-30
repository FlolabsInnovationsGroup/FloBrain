"""
Input hardening shared by the V2 API (tasks, teams, chat, activity).

Every free-text value a client sends is stored as *plain text*. HTML is
stripped server-side so stored values can never carry a script payload,
even if a future client renders them with innerHTML. React already escapes
text on output; this is the second layer.

Use the DRF fields below in serializers instead of ``serializers.CharField``
for any user-supplied text, and ``SafeURLField`` for any user-supplied link.
"""
import html
import re
import unicodedata
from urllib.parse import urlsplit

import nh3
from django.utils.html import strip_tags
from rest_framework import serializers

# Control characters except tab (\t), newline (\n) and carriage return (\r).
_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
# Bodies of elements whose *content* is executable or invisible. strip_tags
# removes the tags but keeps their text, so drop these blocks first.
_DANGEROUS_BLOCKS = re.compile(
    r"<\s*(script|style|iframe|object|embed|template|noscript)\b[^>]*>.*?<\s*/\s*\1\s*>",
    re.IGNORECASE | re.DOTALL,
)
# Bidi override characters used for "Trojan Source" style spoofing.
_BIDI_OVERRIDES = re.compile(r"[‪-‮⁦-⁩]")

ALLOWED_URL_SCHEMES = ("http", "https")


def clean_text(value, *, multiline=True):
    """Return ``value`` as safe plain text.

    - drops <script>/<style>/<iframe>... blocks including their content;
    - strips every remaining HTML tag (event handlers live inside tags, so
      ``onerror=`` and friends go with them);
    - unescapes entities once and strips again, so ``&lt;script&gt;`` can't
      be smuggled through as encoded markup;
    - removes control and bidi-override characters;
    - normalises to NFC and trims surrounding whitespace.
    """
    if value is None:
        return value
    text = str(value)
    for _ in range(2):
        text = _DANGEROUS_BLOCKS.sub("", text)
        text = strip_tags(text)
        text = html.unescape(text)
    # A final pass on the unescaped text: anything still shaped like a tag
    # after unescaping is removed.
    text = strip_tags(_DANGEROUS_BLOCKS.sub("", text))
    text = _CONTROL_CHARS.sub("", text)
    text = _BIDI_OVERRIDES.sub("", text)
    text = unicodedata.normalize("NFC", text)
    if not multiline:
        text = " ".join(text.split())
    return text.strip()


def validate_safe_url(value):
    """Allow only absolute http(s) URLs with a host.

    Blocks ``javascript:``, ``data:``, ``vbscript:``, ``file:`` and
    protocol-relative/relative URLs.
    """
    if value is None:
        return value
    url = str(value).strip()
    if any(ch in url for ch in ("\n", "\r", "\t", " ", "<", ">", '"')):
        raise serializers.ValidationError("Enter a valid URL.")
    parts = urlsplit(url)
    if parts.scheme.lower() not in ALLOWED_URL_SCHEMES or not parts.netloc:
        raise serializers.ValidationError(
            "Only absolute http:// or https:// links are allowed."
        )
    return url


class PlainTextField(serializers.CharField):
    """CharField that stores sanitised plain text (see ``clean_text``).

    Blank-after-cleaning values are rejected unless ``allow_blank=True``,
    so ``"<script>x</script>"`` can't sneak in as an empty title.
    """

    def __init__(self, *, multiline=True, **kwargs):
        self.multiline = multiline
        kwargs.setdefault("trim_whitespace", True)
        super().__init__(**kwargs)

    def to_internal_value(self, data):
        if isinstance(data, bool) or not isinstance(data, (str, int, float)):
            self.fail("invalid")
        value = super().to_internal_value(data)
        value = clean_text(value, multiline=self.multiline)
        if value == "" and not self.allow_blank:
            self.fail("blank")
        # Re-check max_length on the cleaned value.
        if self.max_length is not None and len(value) > self.max_length:
            self.fail("max_length", max_length=self.max_length, length=len(value))
        return value


# Formatting the doc editor produces. Keep in step with ALLOWED_TAGS in the
# website's src/lib/api/docs.ts (sanitizeDocHtml).
RICH_HTML_TAGS = frozenset({
    "p", "div", "br", "b", "strong", "i", "em", "u", "h1", "h2", "ul", "ol", "li", "span",
})
_TEXT_ALIGN = re.compile(r"^\s*text-align\s*:\s*(left|center|right|justify)\s*;?\s*$", re.IGNORECASE)


def _keep_text_align(tag, attribute, value):
    """Allow only ``style="text-align: <value>"``; drop every other style."""
    if attribute != "style":
        return None
    match = _TEXT_ALIGN.match(value or "")
    return f"text-align: {match.group(1).lower()}" if match else None


def clean_rich_html(value):
    """Return editor HTML reduced to the formatting allow-list.

    Unknown tags are removed but their text is kept; <script>, <style> and
    similar are removed with their content. Every attribute is dropped except
    a ``text-align`` style, so there are no event handlers, links or URLs.
    Control and bidi-override characters are removed.
    """
    if value is None:
        return value
    text = _CONTROL_CHARS.sub("", str(value))
    text = _BIDI_OVERRIDES.sub("", text)
    cleaned = nh3.clean(
        text,
        tags=set(RICH_HTML_TAGS),
        attributes={tag: {"style"} for tag in RICH_HTML_TAGS},
        attribute_filter=_keep_text_align,
        clean_content_tags={"script", "style", "iframe", "object", "embed", "template", "noscript", "svg", "math"},
        url_schemes=set(),
        link_rel=None,
        strip_comments=True,
    )
    return unicodedata.normalize("NFC", cleaned).strip()


class RichHTMLField(serializers.CharField):
    """CharField that stores editor HTML cleaned by ``clean_rich_html``."""

    def __init__(self, **kwargs):
        kwargs.setdefault("trim_whitespace", False)
        super().__init__(**kwargs)

    def to_internal_value(self, data):
        if isinstance(data, bool) or not isinstance(data, str):
            self.fail("invalid")
        value = clean_rich_html(super().to_internal_value(data))
        if value == "" and not self.allow_blank:
            self.fail("blank")
        if self.max_length is not None and len(value) > self.max_length:
            self.fail("max_length", max_length=self.max_length, length=len(value))
        return value


class SafeURLField(serializers.URLField):
    """URLField limited to absolute http(s) links."""

    def __init__(self, **kwargs):
        kwargs.setdefault("max_length", 2048)
        super().__init__(**kwargs)

    def to_internal_value(self, data):
        value = super().to_internal_value(data)
        return validate_safe_url(value)


class PlainTextListField(serializers.ListField):
    """A bounded list of sanitised, non-empty plain-text strings."""

    def __init__(self, *, item_max_length=1000, max_items=50, **kwargs):
        kwargs.setdefault("child", PlainTextField(max_length=item_max_length))
        kwargs.setdefault("max_length", max_items)
        kwargs.setdefault("allow_empty", True)
        super().__init__(**kwargs)
