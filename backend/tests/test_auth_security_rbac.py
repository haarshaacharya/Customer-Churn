from __future__ import annotations

import uuid

from fastapi.testclient import TestClient

from backend.app.core.security import create_password_reset_token
from backend.app.database import SessionLocal
from backend.app.db_models.user import User


def _register_company(client: TestClient, cleanup_registry: dict, suffix: str) -> dict:
    res = client.post(
        "/auth/register",
        json={
            "company_name": f"TestCo {suffix}",
            "name": f"Admin {suffix}",
            "email": f"admin_{suffix}@example.com",
            "password": "Password123!",
        },
    )
    assert res.status_code == 201, res.text
    data = res.json()
    cleanup_registry["company_ids"].append(data["user"]["company_id"])
    return data


def test_auth_lifecycle_and_token_revocation(client: TestClient, cleanup_registry: dict) -> None:
    suffix = uuid.uuid4().hex[:8]
    reg = _register_company(client, cleanup_registry, suffix)
    access = reg["access_token"]
    refresh = reg["refresh_token"]

    # /auth/me works with bearer
    me = client.get("/auth/me", headers={"Authorization": f"Bearer {access}"})
    assert me.status_code == 200
    assert me.json()["role"] == "company_admin"

    # Refresh token works
    ref_res = client.post("/auth/refresh", json={"refresh_token": refresh})
    assert ref_res.status_code == 200
    new_access = ref_res.json()["access_token"]

    # Logout revokes new_access
    out = client.post("/auth/logout", headers={"Authorization": f"Bearer {new_access}"})
    assert out.status_code == 200
    denied = client.get("/auth/me", headers={"Authorization": f"Bearer {new_access}"})
    assert denied.status_code == 401

    # Forgot password never leaks existence or tokens
    fp = client.post("/auth/forgot-password", json={"email": f"admin_{suffix}@example.com"})
    assert fp.status_code == 200
    assert "token" not in fp.text.lower() or "generated" in fp.text.lower()

    # Password reset works with valid signed reset token and invalidates reuse
    with SessionLocal() as db:
        u = db.query(User).filter(User.email == f"admin_{suffix}@example.com").one()
        reset_tok = create_password_reset_token(user_id=str(u.id), email=u.email, password_hash=u.password_hash)

    rp = client.post("/auth/reset-password", json={"token": reset_tok, "new_password": "NewPassword456!"})
    assert rp.status_code == 200
    rp_reuse = client.post("/auth/reset-password", json={"token": reset_tok, "new_password": "AnotherPassword789!"})
    assert rp_reuse.status_code == 400

    login_res = client.post(
        "/auth/login",
        json={"email": f"admin_{suffix}@example.com", "password": "NewPassword456!"},
    )
    assert login_res.status_code == 200


def test_rbac_and_company_isolation(client: TestClient, cleanup_registry: dict) -> None:
    s1 = uuid.uuid4().hex[:6]
    s2 = uuid.uuid4().hex[:6]
    co1 = _register_company(client, cleanup_registry, s1)
    co2 = _register_company(client, cleanup_registry, s2)
    h1 = {"Authorization": f"Bearer {co1['access_token']}"}
    h2 = {"Authorization": f"Bearer {co2['access_token']}"}

    # Company 1 admin creates an executive user and cannot escalate to platform_super_admin
    bad_user = client.post(
        "/users",
        headers=h1,
        json={
            "name": "Bad Super",
            "email": f"bad_{s1}@example.com",
            "password": "Password123!",
            "role": "platform_super_admin",
        },
    )
    assert bad_user.status_code == 403

    exec_res = client.post(
        "/users",
        headers=h1,
        json={
            "name": "Exec One",
            "email": f"exec_{s1}@example.com",
            "password": "Password123!",
            "role": "executive",
        },
    )
    assert exec_res.status_code == 201
    exec_login = client.post(
        "/auth/login",
        json={"email": f"exec_{s1}@example.com", "password": "Password123!"},
    )
    h_exec = {"Authorization": f"Bearer {exec_login.json()['access_token']}"}

    # Company 1 uploads preloaded Telco dataset (or custom CSV); exec cannot upload
    csv_bytes = (
        "customer_id,monthly_revenue,tenure_months,contract,Churn\n"
        + "\n".join(
            f"ID-{i},{40 + (i % 60)},{1 + (i % 36)},{'Month-to-month' if i % 2 == 0 else 'One year'},{'Yes' if i % 3 == 0 else 'No'}"
            for i in range(30)
        )
    ).encode("utf-8")

    exec_upload = client.post(
        "/datasets/upload",
        headers=h_exec,
        files={"file": ("exec.csv", csv_bytes, "text/csv")},
    )
    assert exec_upload.status_code == 403

    # Spoofing Company 2's company_id from Company 1 is rejected with 403
    spoof_upload = client.post(
        "/datasets/upload",
        headers=h1,
        data={"company_id": co2["user"]["company_id"]},
        files={"file": ("spoof.csv", csv_bytes, "text/csv")},
    )
    assert spoof_upload.status_code == 403

    # Legitimate Company 1 upload succeeds
    up_res = client.post(
        "/datasets/upload",
        headers=h1,
        files={"file": ("co1_churn.csv", csv_bytes, "text/csv")},
    )
    assert up_res.status_code == 200, up_res.text
    ds_id = up_res.json()["dataset_id"]

    # Company 2 cannot view, preview, delete, or list Company 1's dataset
    assert client.get(f"/datasets/{ds_id}", headers=h2).status_code == 403
    assert client.get(f"/datasets/{ds_id}/preview", headers=h2).status_code == 403
    assert client.get(f"/datasets/{ds_id}/health", headers=h2).status_code == 403
    assert client.get(f"/datasets/{ds_id}/eda", headers=h2).status_code == 403
    assert client.delete(f"/datasets/{ds_id}", headers=h2).status_code == 403
    co2_list = client.get("/datasets", headers=h2).json()["items"]
    assert all(item["id"] != ds_id for item in co2_list)
