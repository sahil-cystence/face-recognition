import os
import signal
import threading

from django.core.management.base import BaseCommand

from apps.attendance.listener import run


class Command(BaseCommand):
    help = "Receive attendance events from all active devices. Run exactly one instance."

    def add_arguments(self, parser):
        parser.add_argument(
            "--poll-seconds",
            type=float,
            default=float(os.environ.get("DEVICE_POLL_SECONDS", "10")),
            help="How often devices without event push (CGI) are read.",
        )

    def handle(self, *args, **options):
        stopping = threading.Event()
        signal.signal(signal.SIGTERM, lambda *_: stopping.set())
        try:
            run(stopping, options["poll_seconds"])
        except KeyboardInterrupt:
            stopping.set()
