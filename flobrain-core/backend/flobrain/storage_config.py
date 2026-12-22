"""Where uploaded files live.

Local disk (MEDIA_ROOT) by default, for development. On ECS Fargate the disk
is wiped on every deploy and not shared between tasks, so production sets
MEDIA_S3_BUCKET and uploads go to a private S3 bucket instead. The task's IAM
role supplies credentials (no keys in env). Files are always read back through
the authenticated download endpoints, never through public or signed URLs.
"""


def storages_from_env(env) -> dict:
    staticfiles = {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}
    bucket = (env.get("MEDIA_S3_BUCKET") or "").strip()
    if not bucket:
        return {
            "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
            "staticfiles": staticfiles,
        }
    options = {
        "bucket_name": bucket,
        "location": (env.get("MEDIA_S3_PREFIX") or "media").strip("/"),
        "default_acl": "private",
        "querystring_auth": True,  # only matters if a URL is ever generated
        "file_overwrite": False,
        "object_parameters": {"ServerSideEncryption": "AES256"},
    }
    region = (env.get("MEDIA_S3_REGION") or env.get("AWS_REGION") or "").strip()
    if region:
        options["region_name"] = region
    return {
        "default": {"BACKEND": "storages.backends.s3.S3Storage", "OPTIONS": options},
        "staticfiles": staticfiles,
    }
