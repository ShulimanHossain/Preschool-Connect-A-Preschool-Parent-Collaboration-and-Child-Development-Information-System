"""Automated unit and API integration tests for Preschool Connect.

Note: All API tests are non-destructive (read-only or auth token issuance)
so they can safely run against the configured database without mutating data.
"""
import sys
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.security import (
    create_token,
    decode_token,
    hash_password,
    needs_password_rehash,
    verify_password,
)
from backend.app.service.rewards import compute_garden_stage


class UnitSecurityAndRewardsTests(unittest.TestCase):
    """White-box unit tests for security helpers and rewards calculations."""

    def test_password_hash_and_verify(self):
        hashed = hash_password("Secret123!")
        self.assertTrue(hashed.startswith("pbkdf2_sha256$600000$"))
        self.assertTrue(verify_password("Secret123!", hashed))
        self.assertFalse(verify_password("WrongPass!", hashed))
        self.assertFalse(needs_password_rehash(hashed))

    def test_legacy_bcrypt_flagged_for_rehash(self):
        self.assertTrue(needs_password_rehash("$2b$12$abcdefghijklmnopqrstuv"))

    def test_jwt_create_and_decode(self):
        token, duration = create_token(42)
        self.assertGreater(duration, 0)
        self.assertEqual(decode_token(token), 42)

    def test_jwt_tampered_signature_rejected(self):
        token, _ = create_token(42)
        tampered = token[:-4] + "AAAA"
        with self.assertRaises(Exception):
            decode_token(tampered)

    def test_garden_stage_thresholds(self):
        self.assertEqual(compute_garden_stage(0), (0, "Seed", 3))
        self.assertEqual(compute_garden_stage(3), (1, "Sprout", 8))
        self.assertEqual(compute_garden_stage(8), (2, "Small plant", 15))
        self.assertEqual(compute_garden_stage(15), (3, "Blooming", 25))
        self.assertEqual(compute_garden_stage(25), (4, "Full garden", None))
        self.assertEqual(compute_garden_stage(40), (4, "Full garden", None))


class ApiIntegrationTests(unittest.TestCase):
    """Black-box API integration tests using FastAPI TestClient."""

    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def _demo_token(self, role: str) -> str:
        res = self.client.post("/api/v1/auth/demo-login", json={"role": role})
        self.assertEqual(res.status_code, 200, res.text)
        return res.json()["access_token"]

    def test_health_endpoint(self):
        res = self.client.get("/health")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json(), {"status": "ok", "database": "connected"})

    def test_public_pages_serve_html(self):
        for path in ("/", "/portal.html", "/signin", "/register"):
            res = self.client.get(path)
            self.assertEqual(res.status_code, 200, f"Failed for {path}")
            self.assertIn("text/html", res.headers.get("content-type", ""))

    def test_invalid_login_returns_401(self):
        res = self.client.post(
            "/api/v1/auth/login",
            json={"identifier": "nonexistent@example.com", "password": "wrong"},
        )
        self.assertEqual(res.status_code, 401)

    def test_demo_login_and_me_for_all_roles(self):
        for role in ("parent", "teacher", "admin"):
            token = self._demo_token(role)
            me = self.client.get(
                "/api/v1/auth/me",
                headers={"Authorization": f"Bearer {token}"},
            )
            self.assertEqual(me.status_code, 200)
            self.assertEqual(me.json()["user"]["role"], role)

    def test_rbac_blocks_parent_from_admin_accounts(self):
        token = self._demo_token("parent")
        res = self.client.get(
            "/api/v1/accounts",
            headers={"Authorization": f"Bearer {token}"},
        )
        self.assertEqual(res.status_code, 403)

    def test_rbac_blocks_unauthenticated_access(self):
        res = self.client.get("/api/v1/students")
        self.assertEqual(res.status_code, 401)

    def test_public_enrollment_options(self):
        res = self.client.get("/api/v1/public/enrollment-options")
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertIn("years", body)
        self.assertIn("classes", body)

    def test_rewards_categories_and_badges_catalogue(self):
        token = self._demo_token("teacher")
        headers = {"Authorization": f"Bearer {token}"}

        cats = self.client.get("/api/v1/rewards/categories", headers=headers)
        self.assertEqual(cats.status_code, 200)
        self.assertEqual(len(cats.json()), 8)

        badges = self.client.get("/api/v1/badges", headers=headers)
        self.assertEqual(badges.status_code, 200)
        self.assertGreaterEqual(len(badges.json()), 15)

    def test_admin_can_list_core_resources(self):
        token = self._demo_token("admin")
        headers = {"Authorization": f"Bearer {token}"}
        for endpoint in (
            "/api/v1/accounts",
            "/api/v1/students",
            "/api/v1/academic-years",
            "/api/v1/classes",
            "/api/v1/sections",
            "/api/v1/enrollments",
            "/api/v1/rewards/overview",
        ):
            res = self.client.get(endpoint, headers=headers)
            self.assertEqual(res.status_code, 200, f"Failed for {endpoint}: {res.text}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
