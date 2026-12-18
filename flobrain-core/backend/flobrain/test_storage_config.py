from django.test import SimpleTestCase

from flobrain.storage_config import storages_from_env


class StorageConfigTests(SimpleTestCase):
    def test_local_disk_by_default(self):
        self.assertEqual(
            storages_from_env({})["default"]["BACKEND"], "django.core.files.storage.FileSystemStorage"
        )

    def test_private_encrypted_s3_when_bucket_set(self):
        config = storages_from_env({"MEDIA_S3_BUCKET": "fb-uploads", "AWS_REGION": "us-east-1"})
        default = config["default"]
        self.assertEqual(default["BACKEND"], "storages.backends.s3.S3Storage")
        options = default["OPTIONS"]
        self.assertEqual(options["bucket_name"], "fb-uploads")
        self.assertEqual(options["location"], "media")
        self.assertEqual(options["default_acl"], "private")
        self.assertFalse(options["file_overwrite"])
        self.assertEqual(options["object_parameters"], {"ServerSideEncryption": "AES256"})
        self.assertEqual(options["region_name"], "us-east-1")

    def test_s3_backend_imports_and_builds(self):
        from django.core.files.storage import storages  # noqa: F401
        from storages.backends.s3 import S3Storage

        storage = S3Storage(**storages_from_env({"MEDIA_S3_BUCKET": "fb-uploads"})["default"]["OPTIONS"])
        self.assertEqual(storage.bucket_name, "fb-uploads")
