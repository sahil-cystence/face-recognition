from django.core.management.base import BaseCommand, CommandError

from integrations.dahua.base import SDKUnavailable


class Command(BaseCommand):
    help = "Load the native Dahua NetSDK on this machine and report its version."

    def handle(self, *args, **options):
        from integrations.dahua.netsdk.loader import find_library
        from integrations.dahua.netsdk.sdk import get_sdk

        try:
            self.stdout.write(f"Library: {find_library()}")
            self.stdout.write(self.style.SUCCESS(f"Loaded, version {get_sdk().version}"))
        except SDKUnavailable as exc:
            raise CommandError(str(exc)) from exc
