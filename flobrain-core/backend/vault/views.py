"""
FloVault API (contract: flobrain-website/src/types/vault.ts, src/lib/vault-api.ts)

  GET    /api/vault/files/                    search / recent  {count, results}
  POST   /api/vault/files/                    upload (multipart) -> pending approval
  POST   /api/vault/files/duplicates/         files that look like a new upload
  GET    /api/vault/files/{id}/               {file, versions, related}
  PATCH  /api/vault/files/{id}/               {is_starred}
  DELETE /api/vault/files/{id}/               team leads and admins only
  GET    /api/vault/files/{id}/download/      authenticated download
  GET    /api/vault/filters/                  dropdown values
  GET    /api/vault/approvals/                pending uploads for the reviewer
  POST   /api/vault/approvals/{id}/           {decision: approve|request_changes, note}

Visibility: files of teams the caller belongs to (admins: all). Anything
else is 404 so ids don't leak. Pending uploads are hidden from search,
recent, related and duplicates; only the uploader and reviewers (leads of
the file's team, admins) can open them.
"""
import json
import os
import re

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.http import FileResponse
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.decorators import api_view, parser_classes, throttle_classes
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from flobrain.api_support import V2UploadThrottle, V2WriteThrottle, authenticate, forbidden, unauthorized
from flobrain.sanitize import PlainTextField, PlainTextListField, SafeURLField, clean_text
from projects.models import Project
from tasks.collab_views import ALLOWED_UPLOADS
from teams.models import Team, TeamMember

from .models import VaultDocument, VaultFile, VaultStar

# ---------------------------------------------------------------- constants

VAULT_UPLOADS = dict(ALLOWED_UPLOADS)
VAULT_UPLOADS["zip"] = ("application/zip", lambda head: head.startswith(b"PK\x03\x04"))
VAULT_UPLOADS["fig"] = ("application/octet-stream", lambda head: head.startswith(b"fig-kiwi"))

FILE_TYPE_LABELS = {
    "pdf": "PDF", "docx": "Doc", "txt": "Text", "md": "Text", "csv": "CSV",
    "xlsx": "XLSX", "pptx": "Slides", "zip": "ZIP", "fig": "Figma",
    "png": "Image", "jpg": "Image", "jpeg": "Image", "gif": "Image", "webp": "Image",
}
DEFAULT_FILE_TYPES = ["Figma", "PDF", "Doc", "ZIP", "XLSX"]
DEFAULT_VERSIONS = ["v1", "v2", "v3", "v4", "v5"]
SEARCHABLE_STATUSES = [VaultFile.STATUS_WIP, VaultFile.STATUS_APPROVED, VaultFile.STATUS_OUTDATED]
STOP_WORDS = set(
    "a an and the for of or to in on find locate newest latest show me all page file files".split()
)
ORDERINGS = {
    "-updated_at": ("-updated_at", "-id"),
    "updated_at": ("updated_at", "id"),
    "title": ("title", "id"),
    "-title": ("-title", "-id"),
}
VERSION_RE = re.compile(r"^v?\d{1,4}(\.\d{1,4}){0,3}$", re.IGNORECASE)
VERSION_TOKEN_RE = re.compile(r"^v\d+(\.\d+)*$")
MAX_RESULTS = 200
MAX_PARAM_LENGTH = 200


# ---------------------------------------------------------------- access

def _is_admin(user):
    return user.roles.filter(name="admin").exists()


def _member_team_ids(user):
    return set(TeamMember.objects.filter(user=user).values_list("team_id", flat=True))


def _lead_team_ids(user):
    return set(TeamMember.objects.filter(user=user, role="lead").values_list("team_id", flat=True))


class Access:
    """Per-request view of what the caller may see and do."""

    def __init__(self, user):
        self.user = user
        self.admin = _is_admin(user)
        self.team_ids = _member_team_ids(user)
        self.lead_team_ids = _lead_team_ids(user)

    def files(self):
        qs = VaultFile.objects.select_related(
            "document__team", "document__project", "uploaded_by", "document_owner"
        )
        if not self.admin:
            qs = qs.filter(document__team_id__in=self.team_ids)
        return qs

    def listed_files(self):
        return self.files().exclude(status=VaultFile.STATUS_PENDING)

    def can_review(self, vault_file):
        return self.admin or vault_file.document.team_id in self.lead_team_ids

    def can_remove(self, vault_file):
        return self.can_review(vault_file)

    def can_open(self, vault_file):
        if vault_file.status != VaultFile.STATUS_PENDING:
            return True
        return vault_file.uploaded_by_id == self.user.id or self.can_review(vault_file)

    def get_file(self, file_id):
        vault_file = self.files().filter(id=file_id).first()
        if vault_file is None or not self.can_open(vault_file):
            return None
        return vault_file

    def starred_ids(self, files):
        ids = [f.id for f in files]
        return set(VaultStar.objects.filter(user=self.user, file_id__in=ids).values_list("file_id", flat=True))


def _not_found():
    return Response({"detail": "File not found."}, status=status.HTTP_404_NOT_FOUND)


def _bad_request(errors):
    return Response(errors, status=status.HTTP_400_BAD_REQUEST)


# ---------------------------------------------------------------- payloads

def _name(user):
    if user is None:
        return ""
    return user.username or user.email or ""


def file_payload(vault_file, access, starred_ids):
    doc = vault_file.document
    return {
        "id": str(vault_file.id),
        "title": vault_file.title,
        "file_name": vault_file.file_name,
        "file_type": vault_file.file_type,
        "team": doc.team.name if doc.team_id else "",
        "project": doc.project.name if doc.project_id else "",
        "version": vault_file.version,
        "status": vault_file.status,
        "size_bytes": vault_file.size_bytes,
        "is_starred": vault_file.id in starred_ids,
        "uploaded_by": _name(vault_file.uploaded_by),
        "document_owner": _name(vault_file.document_owner or vault_file.uploaded_by),
        "uploaded_at": vault_file.created_at.isoformat(),
        "updated_at": vault_file.updated_at.isoformat(),
        "tags": list(vault_file.tags or []),
        "keywords": list(vault_file.keywords or []),
        "description": vault_file.description,
        "download_url": f"/api/vault/files/{vault_file.id}/download/" if vault_file.file else None,
        "link_url": vault_file.link_url or None,
        "can_remove": access.can_remove(vault_file),
        "superseded_by": str(vault_file.superseded_by_id) if vault_file.superseded_by_id else None,
        "review_note": vault_file.review_note or None,
    }


def files_payload(files, access):
    starred = access.starred_ids(files)
    return [file_payload(f, access, starred) for f in files]


# ---------------------------------------------------------------- search

def search_terms(text):
    words = re.split(r"[^\w/]+", (text or "").lower())
    return [w for w in words if len(w) > 1 and w not in STOP_WORDS]


def _version_q(version):
    version = version.lower()
    return Q(version__iexact=version) | Q(version__istartswith=f"{version}.")


def _search(access, params):
    errors = {}
    for key, value in params.items():
        if len(value) > MAX_PARAM_LENGTH:
            errors[key] = [f"At most {MAX_PARAM_LENGTH} characters."]
    status_filter = params.get("status", "")
    if status_filter and status_filter not in SEARCHABLE_STATUSES:
        errors["status"] = [f"Must be one of: {', '.join(SEARCHABLE_STATUSES)}."]
    ordering = params.get("ordering") or "-updated_at"
    if ordering not in ORDERINGS:
        errors["ordering"] = [f"Must be one of: {', '.join(ORDERINGS)}."]
    if errors:
        return None, errors

    qs = access.listed_files()
    query_terms = search_terms(params.get("q"))
    if query_terms:
        any_term = Q()
        for term in query_terms:
            any_term |= Q(search_text__contains=term)
        qs = qs.filter(any_term)
    for term in search_terms(params.get("keyword")):
        qs = qs.filter(search_text__contains=term)
    if params.get("file_type"):
        qs = qs.filter(file_type__iexact=params["file_type"])
    if params.get("team"):
        qs = qs.filter(document__team__name__iexact=params["team"])
    if params.get("project"):
        qs = qs.filter(document__project__name__iexact=params["project"])
    if params.get("version"):
        qs = qs.filter(_version_q(params["version"]))
    if status_filter:
        qs = qs.filter(status=status_filter)
    return qs.order_by(*ORDERINGS[ordering]), None


SEARCH_PARAMS = ("q", "keyword", "file_type", "team", "project", "version", "status", "ordering")


# ---------------------------------------------------------------- upload

def _validate_upload(upload):
    """Return (extension, content_type) or raise ValidationError."""
    name = os.path.basename(upload.name or "")
    shown = clean_text(name, multiline=False)[:100]
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if ext not in VAULT_UPLOADS:
        raise serializers.ValidationError(
            f"'{shown}': file type not allowed. Allowed: {', '.join(sorted(VAULT_UPLOADS))}."
        )
    if upload.size == 0:
        raise serializers.ValidationError(f"'{shown}' is empty.")
    if upload.size > settings.VAULT_FILE_MAX_BYTES:
        raise serializers.ValidationError(
            f"'{shown}' is larger than {settings.VAULT_FILE_MAX_BYTES // (1024 * 1024)} MB."
        )
    content_type, check = VAULT_UPLOADS[ext]
    upload.seek(0)
    head = upload.read(16)
    upload.seek(0)
    if check is not None:
        if not check(head):
            raise serializers.ValidationError(f"'{shown}' does not look like a .{ext} file.")
    else:
        sample = upload.read(64 * 1024)
        upload.seek(0)
        if b"\x00" in sample:
            raise serializers.ValidationError(f"'{shown}' is not a text file.")
        try:
            sample.decode("utf-8")
        except UnicodeDecodeError as exc:
            if exc.start < len(sample) - 4:
                raise serializers.ValidationError(f"'{shown}' is not UTF-8 text.")
    return ext, content_type


def _list_value(data, key):
    """Accept a JSON array string, repeated form fields or a JSON list."""
    if hasattr(data, "getlist"):
        values = data.getlist(key)
    else:
        values = data.get(key, [])
        if isinstance(values, str):
            values = [values]
    if not isinstance(values, list):
        return values  # the list field reports the type error
    if len(values) == 1 and isinstance(values[0], str) and values[0].strip().startswith("["):
        try:
            parsed = json.loads(values[0])
        except ValueError:
            return values
        return parsed
    return values


def _dedupe(values):
    seen, out = set(), []
    for value in values:
        key = value.lower()
        if key not in seen:
            seen.add(key)
            out.append(value)
    return out


class UploadSerializer(serializers.Serializer):
    file_name = PlainTextField(max_length=255, multiline=False)
    team = serializers.CharField(max_length=255)
    project = serializers.CharField(max_length=255)
    version = serializers.CharField(max_length=20)
    wip = serializers.BooleanField(required=False, default=False)
    description = PlainTextField(max_length=2000, required=False, allow_blank=True, default="")
    change_note = PlainTextField(max_length=500, required=False, allow_blank=True, default="")
    mode = serializers.ChoiceField(choices=["new", "new_version"], required=False, default="new")
    replaces = serializers.CharField(max_length=20, required=False, allow_blank=True)
    link_url = SafeURLField(required=False, allow_blank=True)
    tags = PlainTextListField(item_max_length=50, max_items=20, required=False, default=list)
    keywords = PlainTextListField(item_max_length=50, max_items=20, required=False, default=list)

    def validate_version(self, value):
        value = value.strip()
        if not VERSION_RE.match(value):
            raise serializers.ValidationError("Use a version like v1, v2.3 or 1.0.")
        value = value.lower()
        return value if value.startswith("v") else f"v{value}"

    def validate(self, attrs):
        if attrs["mode"] == "new_version" and not attrs.get("replaces"):
            raise serializers.ValidationError({"replaces": ["Required when mode is new_version."]})
        attrs["tags"] = _dedupe(attrs.get("tags") or [])
        attrs["keywords"] = _dedupe(attrs.get("keywords") or [])
        return attrs


def _resolve_team(access, raw):
    raw = clean_text(raw, multiline=False)
    teams = Team.objects.all() if access.admin else Team.objects.filter(id__in=access.team_ids)
    if raw.isdigit():
        return teams.filter(id=int(raw)).first(), None
    matches = list(teams.filter(name__iexact=raw)[:2])
    if len(matches) > 1:
        return None, "Several of your teams have this name; send the team id instead."
    return (matches[0] if matches else None), None


def _resolve_project(team, raw):
    raw = clean_text(raw, multiline=False)
    projects = Project.objects.filter(team=team)
    if raw.isdigit():
        return projects.filter(id=int(raw)).first(), None
    matches = list(projects.filter(name__iexact=raw)[:2])
    if len(matches) > 1:
        return None, "This team has several projects with this name; send the project id instead."
    return (matches[0] if matches else None), None


def _file_type_for(ext, link_url):
    if ext:
        return FILE_TYPE_LABELS.get(ext, ext.upper())
    host = re.sub(r"^https?://", "", link_url or "").split("/", 1)[0].lower()
    if host == "figma.com" or host.endswith(".figma.com"):
        return "Figma"
    return "Link"


def _create_upload(request, access):
    upload = request.FILES.get("file")
    if len(request.FILES.getlist("file")) > 1:
        return _bad_request({"file": ["Upload one file at a time."]})

    data = {key: request.data.get(key) for key in request.data.keys() if key not in ("file", "tags", "keywords")}
    data = {k: v for k, v in data.items() if v is not None}
    data["tags"] = _list_value(request.data, "tags")
    data["keywords"] = _list_value(request.data, "keywords")
    serializer = UploadSerializer(data=data)
    if not serializer.is_valid():
        return _bad_request(serializer.errors)
    attrs = serializer.validated_data
    link_url = attrs.get("link_url") or ""

    if upload is None and not link_url:
        return _bad_request({"file": ["Attach a file or give a link_url."]})
    if upload is not None and link_url:
        return _bad_request({"link_url": ["Send either a file or a link_url, not both."]})

    ext, content_type = "", ""
    if upload is not None:
        try:
            ext, content_type = _validate_upload(upload)
        except serializers.ValidationError as exc:
            return _bad_request({"file": exc.detail})

    team, error = _resolve_team(access, attrs["team"])
    if error:
        return _bad_request({"team": [error]})
    if team is None:
        return _bad_request({"team": ["Pick one of your teams."]})
    project, error = _resolve_project(team, attrs["project"])
    if error:
        return _bad_request({"project": [error]})
    if project is None:
        return _bad_request({"project": ["Pick a project of the selected team."]})

    document = None
    if attrs["mode"] == "new_version":
        replaces = attrs["replaces"]
        previous = access.get_file(int(replaces)) if replaces.isdigit() else None
        if previous is None:
            return _bad_request({"replaces": ["File not found."]})
        if previous.document.team_id != team.id:
            return _bad_request({"replaces": ["The new version must be uploaded to the same team."]})
        document = previous.document
        if document.versions.filter(version__iexact=attrs["version"]).exists():
            return _bad_request({"version": [f"{attrs['version']} already exists for this file."]})

    title = attrs["file_name"]
    if upload is not None:
        file_name = f"{title}.{ext}"
    else:
        file_name = title

    try:
        with transaction.atomic():
            if document is None:
                document = VaultDocument.objects.create(team=team, project=project, created_by=access.user)
            vault_file = VaultFile(
                document=document,
                title=title,
                file_name=file_name[:300],
                file_type=_file_type_for(ext, link_url),
                version=attrs["version"],
                status=VaultFile.STATUS_WIP if attrs["wip"] else VaultFile.STATUS_PENDING,
                content_type=content_type,
                size_bytes=upload.size if upload is not None else None,
                link_url=link_url,
                uploaded_by=access.user,
                document_owner=access.user,
                tags=attrs["tags"],
                keywords=attrs["keywords"],
                description=attrs["description"],
                change_note=attrs["change_note"] or ("First upload." if attrs["mode"] == "new" else ""),
            )
            if upload is not None:
                vault_file.file.save(f"{ext}", upload, save=False)
            vault_file.refresh_search_text()
            vault_file.save()
    except IntegrityError:
        return _bad_request({"version": ["This version already exists for this file."]})

    _record_upload(access.user, vault_file)
    result_status = "wip" if vault_file.status == VaultFile.STATUS_WIP else "pending_approval"
    return Response({"id": str(vault_file.id), "status": result_status}, status=status.HTTP_201_CREATED)


def _record_upload(user, vault_file):
    try:
        from activity.models import ActivityLog
        from activity.signals import record
    except ImportError:  # pragma: no cover
        return
    doc = vault_file.document
    record(
        ActivityLog.TYPE_FILE,
        actor=user,
        team=doc.team,
        project=doc.project,
        target=vault_file,
        details=f"Uploaded to FloVault: {vault_file.title} {vault_file.version}",
    )


# ---------------------------------------------------------------- views

@api_view(["GET", "POST"])
@parser_classes([MultiPartParser, FormParser, JSONParser])
@throttle_classes([V2UploadThrottle])
def vault_files(request):
    user = authenticate(request)
    if not user:
        return unauthorized()
    access = Access(user)

    if request.method == "POST":
        return _create_upload(request, access)

    params = {key: request.query_params.get(key, "").strip() for key in SEARCH_PARAMS}
    qs, errors = _search(access, params)
    if errors:
        return _bad_request(errors)
    count = qs.count()
    files = list(qs[:MAX_RESULTS])
    return Response({"count": count, "results": files_payload(files, access)})


class DuplicateCheckSerializer(serializers.Serializer):
    file_name = PlainTextField(max_length=255, multiline=False)
    project = serializers.CharField(max_length=255)
    team = serializers.CharField(max_length=255, required=False, allow_blank=True)


@api_view(["POST"])
@throttle_classes([V2WriteThrottle])
def vault_duplicates(request):
    user = authenticate(request)
    if not user:
        return unauthorized()
    access = Access(user)
    serializer = DuplicateCheckSerializer(data=request.data)
    if not serializer.is_valid():
        return _bad_request(serializer.errors)
    attrs = serializer.validated_data

    words = {w for w in search_terms(attrs["file_name"]) if not VERSION_TOKEN_RE.match(w)}
    if not words:
        return Response({"matches": []})
    project = clean_text(attrs["project"], multiline=False)
    candidates = access.listed_files()
    if project.isdigit():
        candidates = candidates.filter(document__project_id=int(project))
    else:
        candidates = candidates.filter(document__project__name__iexact=project)
    any_word = Q()
    for word in words:
        any_word |= Q(search_text__contains=word)

    scored = []
    for candidate in candidates.filter(any_word)[:500]:
        title_words = set(search_terms(candidate.title))
        shared = len(words & title_words)
        if shared:
            scored.append((shared, candidate.updated_at, candidate))
    scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
    matches = [item[2] for item in scored[:3]]
    return Response({"matches": files_payload(matches, access)})


@api_view(["GET", "PATCH", "DELETE"])
@throttle_classes([V2WriteThrottle])
def vault_file_detail(request, file_id):
    user = authenticate(request)
    if not user:
        return unauthorized()
    access = Access(user)
    vault_file = access.get_file(file_id)
    if vault_file is None:
        return _not_found()

    if request.method == "PATCH":
        return _set_star(request, access, vault_file)
    if request.method == "DELETE":
        return _delete_file(access, vault_file)

    versions = [
        v for v in vault_file.document.versions.select_related("uploaded_by").order_by("-created_at", "-id")
        if access.can_open(v)
    ]
    related_qs = (
        access.listed_files()
        .filter(document__project_id=vault_file.document.project_id)
        .exclude(document_id=vault_file.document_id)
    )
    tags = {t.lower() for t in vault_file.tags or []}
    related = []
    for candidate in related_qs.order_by("-updated_at")[:200]:
        same_team = candidate.document.team_id == vault_file.document.team_id
        if same_team or tags & {t.lower() for t in candidate.tags or []}:
            related.append(candidate)
        if len(related) == 3:
            break

    starred = access.starred_ids([vault_file] + related)
    return Response({
        "file": file_payload(vault_file, access, starred),
        "versions": [
            {
                "version": v.version,
                "status": v.status,
                "updated_by": _name(v.uploaded_by),
                "updated_at": v.updated_at.isoformat(),
                "change_note": v.change_note,
            }
            for v in versions
        ],
        "related": [file_payload(f, access, starred) for f in related],
    })


def _set_star(request, access, vault_file):
    data = request.data
    if not isinstance(data, dict) or set(data.keys()) != {"is_starred"}:
        return _bad_request({"detail": "Only is_starred can be changed."})
    if not isinstance(data["is_starred"], bool):
        return _bad_request({"is_starred": ["Must be true or false."]})
    if data["is_starred"]:
        VaultStar.objects.get_or_create(user=access.user, file=vault_file)
    else:
        VaultStar.objects.filter(user=access.user, file=vault_file).delete()
    return Response({"id": str(vault_file.id), "is_starred": data["is_starred"]})


def _delete_file(access, vault_file):
    if not access.can_remove(vault_file):
        return forbidden("Only team leads and admins can remove vault files.")
    stored = vault_file.file.name if vault_file.file else None
    storage = vault_file.file.storage
    document = vault_file.document
    with transaction.atomic():
        vault_file.delete()
        if not document.versions.exists():
            document.delete()
        if stored:
            transaction.on_commit(lambda: storage.delete(stored))
    return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(["GET"])
def vault_file_download(request, file_id):
    user = authenticate(request)
    if not user:
        return unauthorized()
    vault_file = Access(user).get_file(file_id)
    if vault_file is None or not vault_file.file:
        return _not_found()
    try:
        handle = vault_file.file.open("rb")
    except FileNotFoundError:
        return _not_found()
    response = FileResponse(
        handle,
        as_attachment=True,
        filename=vault_file.file_name,
        content_type=vault_file.content_type or "application/octet-stream",
    )
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "default-src 'none'; sandbox"
    response["Cache-Control"] = "private, no-store"
    return response


def _version_key(version):
    numbers = re.findall(r"\d+", version)
    return [int(n) for n in numbers] or [0]


@api_view(["GET"])
def vault_filters(request):
    user = authenticate(request)
    if not user:
        return unauthorized()
    access = Access(user)
    teams = Team.objects.all() if access.admin else Team.objects.filter(id__in=access.team_ids)
    listed = access.listed_files()
    file_types = set(DEFAULT_FILE_TYPES) | set(listed.values_list("file_type", flat=True).distinct())
    versions = set(DEFAULT_VERSIONS) | set(listed.values_list("version", flat=True).distinct())
    return Response({
        "file_types": sorted(file_types, key=str.lower),
        "teams": sorted(set(teams.values_list("name", flat=True)), key=str.lower),
        "projects": sorted(
            set(Project.objects.filter(team__in=teams).values_list("name", flat=True)), key=str.lower
        ),
        "versions": sorted(versions, key=_version_key),
        "statuses": SEARCHABLE_STATUSES,
    })


@api_view(["GET"])
def vault_approvals(request):
    user = authenticate(request)
    if not user:
        return unauthorized()
    access = Access(user)
    can_review = access.admin or bool(access.lead_team_ids)
    if not can_review:
        return Response({"can_review": False, "count": 0, "results": []})
    pending = access.files().filter(status=VaultFile.STATUS_PENDING)
    if not access.admin:
        pending = pending.filter(document__team_id__in=access.lead_team_ids)
    files = list(pending.order_by("-created_at", "-id")[:MAX_RESULTS])
    return Response({"can_review": True, "count": pending.count(), "results": files_payload(files, access)})


class ReviewSerializer(serializers.Serializer):
    decision = serializers.ChoiceField(choices=["approve", "request_changes"])
    note = PlainTextField(max_length=2000, required=False, allow_blank=True, default="")

    def validate(self, attrs):
        if attrs["decision"] == "request_changes" and not attrs["note"]:
            raise serializers.ValidationError({"note": ["Say what needs to change."]})
        return attrs


@api_view(["POST"])
@throttle_classes([V2WriteThrottle])
def vault_review(request, file_id):
    user = authenticate(request)
    if not user:
        return unauthorized()
    access = Access(user)
    vault_file = access.get_file(file_id)
    if vault_file is None:
        return _not_found()
    if not access.can_review(vault_file):
        return forbidden("Only leads of this team and admins can review uploads.")
    # Separation of duties: a lead can't approve their own upload (admins can).
    if vault_file.uploaded_by_id == user.id and not access.admin:
        return forbidden("Another lead or an admin has to review your own upload.")
    serializer = ReviewSerializer(data=request.data)
    if not serializer.is_valid():
        return _bad_request(serializer.errors)
    attrs = serializer.validated_data

    with transaction.atomic():
        vault_file = VaultFile.objects.select_for_update().get(id=vault_file.id)
        if vault_file.status != VaultFile.STATUS_PENDING:
            return Response(
                {"detail": "Only uploads waiting for approval can be reviewed."},
                status=status.HTTP_409_CONFLICT,
            )
        now = timezone.now()
        vault_file.reviewed_by = user
        vault_file.reviewed_at = now
        if attrs["decision"] == "approve":
            vault_file.status = VaultFile.STATUS_APPROVED
            vault_file.review_note = None
            vault_file.save()
            VaultFile.objects.filter(
                document_id=vault_file.document_id, status=VaultFile.STATUS_APPROVED
            ).exclude(id=vault_file.id).update(
                status=VaultFile.STATUS_OUTDATED, superseded_by=vault_file, updated_at=now
            )
        else:
            vault_file.status = VaultFile.STATUS_WIP
            vault_file.review_note = attrs["note"]
            vault_file.save()
    return Response({"id": str(vault_file.id), "status": vault_file.status})
