"""
    Django Async management commands.
"""
from __future__ import absolute_import
from __future__ import print_function
from ...command_stats import StatBaseCommand
from six.moves import filter
import six
from six.moves import range
try:
    # No name 'timezone' in module 'django.utils'
    # pylint: disable=E0611
    from django.utils import timezone
except ImportError: # pragma: no cover
    from datetime import datetime as timezone
from optparse import make_option
from lockfile import FileLock, AlreadyLocked
import os
from hashlib import md5

from ...models import Job
from django.db.models import Q
from django.db import Error as DatabaseError
from traceback import format_exc


def release_locks(locks):
    for l in reversed(locks):
        try:
            l.release()
        except Exception as e:
            print(e)
            print("Error trying to release lock:", l)

def acquire_lock(prefix, filter):
    """Return a decorator for the given lock name
    """
    def decorator(handler):
        """Decorator for lock acquisition
        """
        def handle(*args):
            """Acquire the lock before running the method.
            """
            names = filter.split(',')
            locknames = [prefix + _ for _ in names]
            acquired_locks = []
            for l in locknames:
                lock = FileLock(l)
                try:
                    lock.acquire(timeout=-1)
                    acquired_locks.append(lock)
                except AlreadyLocked: # pragma: no cover
                    print('Lock is already set, aborting:', l)
                    release_locks(acquired_locks)
                    raise Exception('Lock is already set, aborting.', l)
            try:
                handler(*args)
            finally:
                release_locks(acquired_locks)
        return handle
    return decorator

def get_fairness_items(location):
    if not os.path.isfile(location):
        return []

    f = open(location, 'r+')
    lines = f.read()
    f.close()
    return list(filter(bool, lines.split(",")))

def add_fairness_items(location, item):
    if item is None:
        return
    f = open(location, 'a')
    lines = f.write(",%s" % item)
    f.close()

# How many candidate jobs run() fetches per query. It needs only the first
# runnable one; the headroom is for jobs it skips (another worker's share
# under --outof, or a group's final job whose group is not done). Without a
# limit, every iteration fetched the whole priority bucket -- 17K full rows
# for one dead hospital -- to run a single job.
CANDIDATE_FETCH_LIMIT = 100

def clear_fairness_items(location):
    f = open(location, 'w')
    f.close()

def run_queue(which, outof, limit, name_filter, min_priority,
              continue_on_error=False):
    """
        Code that actually executes the jobs in the queue.

        By default the first job that raises stops the pass (the exception
        propagates and the command exits). With continue_on_error the
        failure is printed and the pass moves on to the next job: the job
        has already recorded its error and rescheduled itself (see
        Job.execute), so it will not be picked again in this pass. Database
        errors still stop the pass, since the connection may be unusable.

        This implementation is pretty ugly, but does behave in the
        right way.
    """
    location = 'last_processed_items_%s_%s_%s.dat' % (which, outof, md5(name_filter.encode()).hexdigest())
    for _ in range(limit):
        now = timezone.now()
        def run(jobs):
            """Run the jobs handed to it
            """
            for job in jobs[:CANDIDATE_FETCH_LIMIT]:
                if job.id % outof == which % outof:
                    if (job.group and job.group.final and
                            job.group.final.pk == job.pk):
                        if not job.group.has_completed(job):
                            continue
                    print("%s: %s: %s" % (job.id, six.text_type(job), job.fairness))
                    add_fairness_items(location, job.fairness)
                    try:
                        job.execute()
                    except DatabaseError:
                        raise
                    except Exception:
                        if not continue_on_error:
                            raise
                        print("Job %s failed, continuing:\n%s" % (
                            job.id, format_exc()))
                    return False
            return True
        fairness_items = get_fairness_items(location)
        candiates_qs = Job.objects.filter(executed=None, cancelled=None)
        if name_filter:
            nq = Q()
            for name in name_filter.split(','):
                nq |= Q(name__startswith=name)
            candiates_qs = candiates_qs.filter(nq)
        by_priority = by_priority_filter = (candiates_qs.exclude(scheduled__gt=now)
            .exclude(priority__lt=min_priority)
            .exclude(fairness__in=fairness_items)
            .order_by('-priority'))
        while True:
            try:
                priority = by_priority[0].priority
            except IndexError:
                clear_fairness_items(location)
                #If we had some fairness filter, try again after clearing the filter.
                if fairness_items:
                    break
                print("No jobs to execute")
                return
            if run(candiates_qs.filter(scheduled__lte=now, priority=priority)
                    .exclude(fairness__in=fairness_items)
                    .order_by('scheduled', 'id')):
                if run(candiates_qs.filter(scheduled=None, priority=priority)
                        .exclude(fairness__in=fairness_items)
                        .order_by('id')):
                    by_priority = by_priority_filter.filter(
                        priority__lt=priority)
                else:
                    break
            else:
                break


class Command(StatBaseCommand):
    """
        Invoke using:
            python manage.py flush_queue
    """
    help = 'Does a single pass over the asynchronous queue'

    def add_arguments(self, parser):
        parser.add_argument(
            '--jobs', '-j', dest='jobs',
            help='The maximum number of jobs to run'
        )
        parser.add_argument(
           '--which', '-w', dest='which',
            help='The worker ID number'
        )
        parser.add_argument(
            '--outof', '-o', dest='outof',
            help='How many workers there are'
        )
        parser.add_argument(
            '--filter', '-f', dest='filter',
            help='Filter jobs by fully qualified name'
        )
        parser.add_argument(
            '--min_priority', '-p', dest='min_priority',
            help='pick jobs with priority greater than min_priority'
        )
        parser.add_argument(
            '--continue-on-error', dest='continue_on_error',
            action='store_true', default=False,
            help='log a failing job and go on to the next one, instead of '
                 'stopping the pass at the first failure'
        )

    def handle(self, **options):
        """
            Command implementation.
        """
        jobs_limit = int(options.get('jobs') or 300)
        which = int(options.get('which') or 0)
        outof = int(options.get('outof') or 1)
        name_filter = str(options.get('filter') or '')
        min_priority = int(options.get('min_priority') or -21)
        continue_on_error = bool(options.get('continue_on_error'))
        acquire_lock('async_flush_queue%s' % (which), name_filter)(
            run_queue)(which, outof, jobs_limit, name_filter, min_priority,
                       continue_on_error)
