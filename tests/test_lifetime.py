"""Run with python -m unittest discover -s tests -p test_lifetime.py."""
import sqlite3
import tempfile
import unittest
from pathlib import Path

from manual_access import (
    claim_grants, grant_lifetime, is_lifetime_grantee, lifetime_candidates, reserve_grants,
)


class LifetimeTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "test.db"
        self.db = sqlite3.connect(self.path)
        self.addCleanup(self.db.close)
        self.db.executescript("""
            CREATE TABLE clients (user_id TEXT PRIMARY KEY, username TEXT);
            CREATE TABLE subscriptions (
                user_id TEXT PRIMARY KEY, status TEXT, tier TEXT, paid_until TEXT,
                funnel_step INTEGER DEFAULT 0, blocked INTEGER DEFAULT 0, funnel_next_at TEXT, renewal_stage INTEGER, renewal_next_at TEXT,
                renewal_reminder_sent INTEGER DEFAULT 0, created_at TEXT, updated_at TEXT
            );
            CREATE TABLE events(user_id TEXT,event_type TEXT,metadata_json TEXT,created_at TEXT);
            INSERT INTO clients VALUES ('1','DemoUser');
            INSERT INTO subscriptions(user_id,status,funnel_next_at) VALUES ('1','trial','due');
            INSERT INTO subscriptions(user_id,status,tier,paid_until)
                VALUES ('2','active','3m','2030-01-01');
        """)

    def test_existing_user_and_restart(self):
        self.assertEqual(lifetime_candidates(self.path, "@demouser"), (None, ["1"]))
        self.assertFalse(grant_lifetime(self.path, 1, "renamed", "DemoUser"))
        for _ in range(2):
            self.assertTrue(grant_lifetime(self.path, 1, "DemoUser", "@demouser"))
        self.assertEqual(lifetime_candidates(self.path, "DemoUser"), ("1", []))
        self.assertTrue(is_lifetime_grantee(self.path, 1))
        self.assertFalse(grant_lifetime(self.path, 2, "DemoUser", "demouser"))
        self.assertEqual(self.db.execute(
            "SELECT status,paid_until,funnel_next_at,renewal_next_at FROM subscriptions ORDER BY user_id"
        ).fetchall(), [("active", None, None, None), ("active", "2030-01-01", None, None)])
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM events").fetchone(), (1,))
        self.assertEqual(len(list(self.path.parent.glob("before-lifetime-*.db"))), 1)

    def test_first_update_and_fixed_term_grants(self):
        reserve_grants(self.path, "test", [
            {"username": "newuser", "tier": "1m"}, {"username": "otheruser", "tier": "3m"},
        ])
        self.assertTrue(grant_lifetime(self.path, 3, "newuser", "newuser"))
        self.assertEqual(claim_grants(self.path, 3, "newuser", lambda *_: None), [])
        result = claim_grants(self.path, 4, "otheruser", lambda *_: (1, "later"))
        self.assertEqual(result[0]["tier"], "3m")
        self.assertFalse(is_lifetime_grantee(self.path, 4))
        self.assertEqual(self.db.execute("PRAGMA quick_check").fetchone(), ("ok",))
