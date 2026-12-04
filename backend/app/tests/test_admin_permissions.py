from app.config import get_settings
from app.models.user import UserRole
from app.tests.test_auth import create_approved_user, login_user, register_user


def _csrf_headers(client):
    settings = get_settings()
    return {settings.CSRF_HEADER_NAME: client.cookies.get(settings.CSRF_COOKIE_NAME)}


def test_unauthenticated_and_analyst_blocked_from_admin_apis(client, db_session):
    # Anonymous access rejected
    assert client.get("/api/admin/approvals/pending").status_code == 401
    assert client.get("/api/admin/users").status_code == 401
    assert client.get("/api/admin/audit-logs").status_code == 401

    # Approved Analyst and Legal Reviewer cannot access any Admin endpoints
    analyst = create_approved_user(db_session, email="analyst@medibridge.example", role=UserRole.ANALYST)
    reg = register_user(client, email="pending.target@medibridge.example")
    target_id = reg.json()["user"]["id"]

    assert login_user(client, analyst.email).status_code == 200
    headers = _csrf_headers(client)

    assert client.get("/api/admin/approvals/pending").status_code == 403
    assert client.get("/api/admin/users").status_code == 403
    assert client.get("/api/admin/audit-logs").status_code == 403
    assert client.post(f"/api/admin/users/{target_id}/approve", headers=headers).status_code == 403
    assert client.post(f"/api/admin/users/{target_id}/reject", json={"reason": "No auth"}, headers=headers).status_code == 403
    assert client.patch(f"/api/admin/users/{analyst.id}/role", json={"role": "ADMIN"}, headers=headers).status_code == 403


def test_primary_admin_cannot_be_demoted_or_suspended_and_admin_cannot_self_modify_role(client, db_session):
    primary_admin = create_approved_user(
        db_session,
        email="security-admin@medibridge.example",
        role=UserRole.ADMIN,
        is_primary_admin=True,
    )
    secondary_admin = create_approved_user(
        db_session,
        email="second-admin@medibridge.example",
        role=UserRole.ADMIN,
        is_primary_admin=False,
    )

    assert login_user(client, secondary_admin.email).status_code == 200
    headers = _csrf_headers(client)

    # Cannot demote or suspend primary admin
    assert client.patch(f"/api/admin/users/{primary_admin.id}/role", json={"role": "ANALYST"}, headers=headers).status_code == 403
    assert client.post(f"/api/admin/users/{primary_admin.id}/suspend", headers=headers).status_code == 403

    # Cannot change own role or suspend self
    assert client.patch(f"/api/admin/users/{secondary_admin.id}/role", json={"role": "ANALYST"}, headers=headers).status_code == 403
    assert client.post(f"/api/admin/users/{secondary_admin.id}/suspend", headers=headers).status_code == 403

    # Can promote/demote ordinary non-primary user
    analyst = create_approved_user(db_session, email="promote@medibridge.example", role=UserRole.ANALYST)
    promote_resp = client.patch(
        f"/api/admin/users/{analyst.id}/role",
        json={"role": "LEGAL_REVIEWER"},
        headers=headers,
    )
    assert promote_resp.status_code == 200
    assert promote_resp.json()["role"] == "LEGAL_REVIEWER"
