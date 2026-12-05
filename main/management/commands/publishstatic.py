import mimetypes
import os
import subprocess
from urllib.parse import urlsplit

from django.conf import settings
from django.contrib.staticfiles.storage import staticfiles_storage
from django.core.management import BaseCommand, CommandError, call_command


class Command(BaseCommand):
    help = "Collect and upload a Disco release's static files to Cloudflare R2."

    def handle(self, *args, **options):
        import boto3

        required = (
            "R2_BUCKET",
            "R2_ENDPOINT",
            "R2_ACCESS_KEY_ID",
            "R2_SECRET_ACCESS_KEY",
            "R2_STATIC_ORIGIN",
            "DISCO_DEPLOYMENT_NUMBER",
        )
        missing = [name for name in required if not os.getenv(name)]
        if missing:
            raise CommandError(f"Missing environment variables: {', '.join(missing)}")

        call_command("collectstatic", interactive=False)
        prefix = urlsplit(settings.STATIC_URL).path.strip("/")
        client = boto3.client(
            "s3",
            endpoint_url=os.environ["R2_ENDPOINT"],
            region_name="auto",
            aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"],
            aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
        )
        manifest = settings.STATIC_ROOT / staticfiles_storage.manifest_name
        for path in settings.STATIC_ROOT.rglob("*"):
            if not path.is_file() or path == manifest:
                continue
            relative_path = path.relative_to(settings.STATIC_ROOT).as_posix()
            content_type = (
                mimetypes.guess_file_type(path)[0] or "application/octet-stream"
            )
            client.upload_file(
                str(path),
                os.environ["R2_BUCKET"],
                f"{prefix}/{relative_path}",
                ExtraArgs={
                    "ContentType": content_type,
                    "CacheControl": "public, max-age=31536000, immutable",
                },
            )

        asset_url = staticfiles_storage.url("admin/css/base.css")
        try:
            subprocess.run(
                [
                    "curl",
                    "--fail",
                    "--silent",
                    "--show-error",
                    "--retry",
                    "2",
                    "--max-time",
                    "15",
                    "--output",
                    "/dev/null",
                    "--",
                    asset_url,
                ],
                check=True,
            )
        except subprocess.CalledProcessError as exc:
            raise CommandError(f"Static asset is unavailable: {asset_url}") from exc
        self.stdout.write(f"Published static files to {settings.STATIC_URL}")
