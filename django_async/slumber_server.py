"""
    Async Slumber server configuration
"""
from __future__ import absolute_import
from slumber import configure

from .models import Job, Group
from .slumber_operations import Schedule, Progress


configure(Job, operations_extra=[
    (Schedule, 'schedule')
])

configure(Group, operations_extra=[
    (Progress, 'progress'),
])

