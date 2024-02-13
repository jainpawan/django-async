"""
    Django manage.py command to show the queue health
"""
from __future__ import absolute_import
from __future__ import print_function
from django.core.management.base import BaseCommand
from simplejson import dumps

from django_async.api import health


class Command(BaseCommand):
    """
        Invoke using:
            python manage.py queue_health
    """
    help = 'Prints information about the queue in JSON format.'

    def handle(self, **options):
        """Command implementation.
        """
        print(dumps(health()))

