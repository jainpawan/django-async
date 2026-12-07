"""
Tests for flush_queue's continue_on_error option.

These call run_queue directly: call_command trips over StatBaseCommand,
which only sets self.command in run_from_argv.
"""
from __future__ import absolute_import
import os
import tempfile

from django.db import OperationalError, connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from ..api import schedule
from ..management.commands.flush_queue import (
    CANDIDATE_FETCH_LIMIT, run_queue)
from ..models import Job


def ok_job(*args, **kwargs):
    pass


def failing_job(*args, **kwargs):
    raise Exception("hospital is down")


def db_error_job(*args, **kwargs):
    raise OperationalError("server has gone away")


class TestContinueOnError(TestCase):
    def setUp(self):
        # run_queue keeps a fairness file in the working directory.
        self.cwd = os.getcwd()
        self.tmp = tempfile.mkdtemp()
        os.chdir(self.tmp)

    def tearDown(self):
        os.chdir(self.cwd)

    def run_pass(self, continue_on_error, limit=10):
        run_queue(0, 1, limit, '', -21, continue_on_error)

    def test_default_stops_at_the_first_failure(self):
        failing = schedule(failing_job)
        good = schedule(ok_job)
        with self.assertRaises(Exception):
            self.run_pass(continue_on_error=False)
        self.assertIsNone(Job.objects.get(pk=good.pk).executed)
        self.assertEqual(Job.objects.get(pk=failing.pk).errors.count(), 1)

    def test_continue_on_error_runs_the_rest(self):
        failing = schedule(failing_job)
        good = schedule(ok_job)
        self.run_pass(continue_on_error=True)
        self.assertIsNotNone(Job.objects.get(pk=good.pk).executed)
        failing = Job.objects.get(pk=failing.pk)
        self.assertIsNone(failing.executed)
        # Recorded and rescheduled exactly as before: one error, picked once.
        self.assertEqual(failing.errors.count(), 1)
        self.assertIsNotNone(failing.scheduled)
        self.assertEqual(failing.priority, 4)

    def test_several_failures_in_one_pass(self):
        failures = [schedule(failing_job) for _ in range(3)]
        good = schedule(ok_job)
        self.run_pass(continue_on_error=True)
        self.assertIsNotNone(Job.objects.get(pk=good.pk).executed)
        for job in failures:
            self.assertEqual(Job.objects.get(pk=job.pk).errors.count(), 1)

    def test_database_errors_still_stop_the_pass(self):
        schedule(db_error_job)
        good = schedule(ok_job)
        with self.assertRaises(OperationalError):
            self.run_pass(continue_on_error=True)
        self.assertIsNone(Job.objects.get(pk=good.pk).executed)

    def test_candidate_query_is_limited(self):
        for _ in range(CANDIDATE_FETCH_LIMIT + 5):
            schedule(ok_job)
        with CaptureQueriesContext(connection) as queries:
            self.run_pass(continue_on_error=True, limit=1)
        selects = [q["sql"] for q in queries.captured_queries
                   if q["sql"].startswith("SELECT") and "ORDER BY" in q["sql"]
                   and '"id" ASC' in q["sql"]]
        self.assertTrue(selects)
        for sql in selects:
            self.assertIn("LIMIT %d" % CANDIDATE_FETCH_LIMIT, sql)

    def test_two_fairness_values_alternate_with_failures(self):
        # One hospital down (fairness 1), one healthy (fairness 2): the
        # healthy one still gets every other turn.
        dead = [schedule(failing_job, fairness=1) for _ in range(5)]
        healthy = [schedule(ok_job, fairness=2) for _ in range(5)]
        self.run_pass(continue_on_error=True, limit=200)
        for job in healthy:
            self.assertIsNotNone(Job.objects.get(pk=job.pk).executed)
        for job in dead:
            # Failed once each, then rescheduled out of this pass.
            self.assertEqual(Job.objects.get(pk=job.pk).errors.count(), 1)
