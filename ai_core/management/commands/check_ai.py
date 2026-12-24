import os

from django.core.management.base import BaseCommand, CommandError

from ai_core.questions import DraftError, endpoint, request_provider


class Command(BaseCommand):
    help = "Probe AI connectivity without sending an API key or generating a question."

    def handle(self, **options):
        try:
            url = endpoint()
            self.stdout.write(f"GapGPT host matches: {url.hostname == 'api.gapgpt.ir'}")
            self.stdout.write(f"Chat path matches: {url.path == '/v1/chat/completions'}")
            self.stdout.write(f"Model is gpt-4o-mini: {os.getenv('AI_MODEL', '').strip() == 'gpt-4o-mini'}")
            self.stdout.write(f"Key present: {bool(os.getenv('AI_API_KEY', '').strip())}")
            status = request_provider()
        except DraftError as exc:
            raise CommandError(str(exc)) from None
        self.stdout.write(f"HTTPS reachable (HEAD HTTP {status}). "
                          "This checks connectivity only. No key or lesson sent.")
