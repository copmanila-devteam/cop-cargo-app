"""Toggle or check maintenance mode."""
from django.core.management.base import BaseCommand
from django.conf import settings


class Command(BaseCommand):
    help = 'Toggle or check maintenance mode'

    def add_arguments(self, parser):
        parser.add_argument(
            '--enable',
            action='store_true',
            help='Enable maintenance mode',
        )
        parser.add_argument(
            '--disable',
            action='store_true',
            help='Disable maintenance mode',
        )
        parser.add_argument(
            '--status',
            action='store_true',
            help='Show current maintenance mode status',
        )

    def handle(self, *args, **options):
        if options['status']:
            mode = getattr(settings, 'MAINTENANCE_MODE', False)
            self.stdout.write(f'Maintenance mode: {"ENABLED" if mode else "DISABLED"}')
            return

        if options['enable'] and options['disable']:
            self.stderr.write('Cannot use --enable and --disable together')
            return

        if options['enable']:
            settings.MAINTENANCE_MODE = True
            self.stdout.write(self.style.SUCCESS('Maintenance mode ENABLED'))
            self.stdout.write(self.style.WARNING(
                'Note: This only affects this command\'s own process, not the running site. '
                'To switch the live site, use Admin > Ops_Reports > Maintenance mode.'
            ))
            return

        if options['disable']:
            settings.MAINTENANCE_MODE = False
            self.stdout.write(self.style.SUCCESS('Maintenance mode DISABLED'))
            self.stdout.write(self.style.WARNING(
                'Note: This only affects this command\'s own process, not the running site. '
                'To switch the live site, use Admin > Ops_Reports > Maintenance mode.'
            ))
            return

        # Default: show status
        mode = getattr(settings, 'MAINTENANCE_MODE', False)
        self.stdout.write(f'Maintenance mode: {"ENABLED" if mode else "DISABLED"}')
        self.stdout.write('')
        self.stdout.write('Usage:')
        self.stdout.write('  python manage.py maintenance --status')
        self.stdout.write('  python manage.py maintenance --enable')
        self.stdout.write('  python manage.py maintenance --disable')
