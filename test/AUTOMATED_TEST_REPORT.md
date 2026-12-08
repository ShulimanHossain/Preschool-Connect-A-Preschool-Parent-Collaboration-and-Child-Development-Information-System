# Automated Test Report — Preschool Connect

- **Date:** 2026-12-08
- **Test Suite:** [`test/automated_tests.py`](automated_tests.py)
- **Command Executed:**
  ```powershell
  .\.venv\Scripts\python.exe test\automated_tests.py
  ```
- **Environment:** Python 3.10.0 (`.venv`), FastAPI `TestClient`, Supabase PostgreSQL
- **Summary:** **14 / 14 passed** in **15.129s** (`OK`, 0 failures, 0 errors, 0 skipped)

---

## Test Results Breakdown

### 1. Unit Tests (`UnitSecurityAndRewardsTests` — 5/5 Passed)
| Test Case | Target | Result |
| :--- | :--- | :--- |
| `test_password_hash_and_verify` | `hash_password`, `verify_password`, `needs_password_rehash` | **PASS** |
| `test_legacy_bcrypt_flagged_for_rehash` | `needs_password_rehash` (`$2b$` prefix) | **PASS** |
| `test_jwt_create_and_decode` | `create_token`, `decode_token` | **PASS** |
| `test_jwt_tampered_signature_rejected` | `decode_token` signature verification | **PASS** |
| `test_garden_stage_thresholds` | `compute_garden_stage` (`0, 3, 8, 15, 25, 40`) | **PASS** |

### 2. API Integration Tests (`ApiIntegrationTests` — 9/9 Passed)
| Test Case | Endpoint(s) | Result |
| :--- | :--- | :--- |
| `test_health_endpoint` | `GET /health` | **PASS** |
| `test_public_pages_serve_html` | `GET /`, `/portal.html`, `/signin`, `/register` | **PASS** |
| `test_invalid_login_returns_401` | `POST /api/v1/auth/login` | **PASS** |
| `test_demo_login_and_me_for_all_roles` | `POST /api/v1/auth/demo-login`, `GET /api/v1/auth/me` (`parent`, `teacher`, `admin`) | **PASS** |
| `test_rbac_blocks_parent_from_admin_accounts` | `GET /api/v1/accounts` (as parent → `403`) | **PASS** |
| `test_rbac_blocks_unauthenticated_access` | `GET /api/v1/students` (no token → `401`) | **PASS** |
| `test_public_enrollment_options` | `GET /api/v1/public/enrollment-options` | **PASS** |
| `test_rewards_categories_and_badges_catalogue` | `GET /api/v1/rewards/categories`, `GET /api/v1/badges` | **PASS** |
| `test_admin_can_list_core_resources` | `GET /accounts`, `/students`, `/academic-years`, `/classes`, `/sections`, `/enrollments`, `/rewards/overview` | **PASS** |

---

## Raw Test Output

```text
test_admin_can_list_core_resources (__main__.ApiIntegrationTests) ... ok
test_demo_login_and_me_for_all_roles (__main__.ApiIntegrationTests) ... ok
test_health_endpoint (__main__.ApiIntegrationTests) ... ok
test_invalid_login_returns_401 (__main__.ApiIntegrationTests) ... ok
test_public_enrollment_options (__main__.ApiIntegrationTests) ... ok
test_public_pages_serve_html (__main__.ApiIntegrationTests) ... ok
test_rbac_blocks_parent_from_admin_accounts (__main__.ApiIntegrationTests) ... ok
test_rbac_blocks_unauthenticated_access (__main__.ApiIntegrationTests) ... ok
test_rewards_categories_and_badges_catalogue (__main__.ApiIntegrationTests) ... ok
test_garden_stage_thresholds (__main__.UnitSecurityAndRewardsTests) ... ok
test_jwt_create_and_decode (__main__.UnitSecurityAndRewardsTests) ... ok
test_jwt_tampered_signature_rejected (__main__.UnitSecurityAndRewardsTests) ... ok
test_legacy_bcrypt_flagged_for_rehash (__main__.UnitSecurityAndRewardsTests) ... ok
test_password_hash_and_verify (__main__.UnitSecurityAndRewardsTests) ... ok

----------------------------------------------------------------------
Ran 14 tests in 15.129s

OK
```
