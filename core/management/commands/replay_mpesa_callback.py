from django.core.management.base import BaseCommand
from django.test import RequestFactory
from django.conf import settings
from pathlib import Path
import json
import shutil

class Command(BaseCommand):
    help = 'Replay saved MPesa callback JSON files to the local mpesa_callback view for offline testing.'

    def add_arguments(self, parser):
        parser.add_argument('--dir', dest='dir', help='Directory containing callback JSON files', default=None)

    def handle(self, *args, **options):
        callbacks_dir = Path(options.get('dir')) if options.get('dir') else Path(settings.BASE_DIR) / 'mpesa_callbacks'
        if not callbacks_dir.exists():
            self.stdout.write(self.style.WARNING(f'Callbacks directory does not exist: {callbacks_dir}'))
            return

        processed_dir = callbacks_dir / 'processed'
        processed_dir.mkdir(parents=True, exist_ok=True)

        rf = RequestFactory()
        from core import views

        files = sorted([p for p in callbacks_dir.glob('*.json') if p.is_file()])
        if not files:
            self.stdout.write(self.style.NOTICE(f'No JSON files found in {callbacks_dir}'))
            return

        for f in files:
            try:
                payload = json.loads(f.read_text())
            except Exception as e:
                self.stdout.write(self.style.ERROR(f'Failed to read/parse {f.name}: {e}'))
                continue

            req = rf.post('/mpesa/callback/', data=json.dumps(payload), content_type='application/json')
            try:
                resp = views.mpesa_callback(req)
                status = getattr(resp, 'status_code', None) or getattr(resp, 'status', 'unknown')
                self.stdout.write(self.style.SUCCESS(f'Processed {f.name} -> status {status}'))
                # move file to processed
                shutil.move(str(f), str(processed_dir / f.name))
            except Exception as e:
                self.stdout.write(self.style.ERROR(f'Error processing {f.name}: {e}'))
