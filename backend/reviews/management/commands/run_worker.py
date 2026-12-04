import logging

from django.core.management.base import BaseCommand

from reviews.worker import run_forever


class Command(BaseCommand):
    help = "Background worker: classifies imported reviews with Gemini."

    def handle(self, *args, **options):
        logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
        run_forever()
