"""
    Django manage.py command to archive old jobs
"""
from __future__ import print_function

from __future__ import absolute_import
from ...command_stats import StatBaseCommand
from ...api import archive_old_jobs


class Command(StatBaseCommand):
    # help = 'Does a single pass over the asynchronous queue'

    # """
    #     Invoke using:
    #         python manage.py queue_health
    # """
    # help = 'Prints information about the queue in JSON format.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--before_days',
            action='store',
            dest='before_days',
            help='before_days'
        )

    def handle(self, **options):
        """Command implementation.
        """
        before_days = options.get('before_days')
        print(archive_old_jobs(int(before_days)))

