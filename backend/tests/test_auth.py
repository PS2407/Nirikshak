from tests.conftest import OWNER_EMAIL, OWNER_PASSWORD, make_client


async def test_health(anon):
    r = await anon.get("/api/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


async def test_requires_login(anon):
    assert (await anon.get("/api/dashboard")).status_code == 401
    assert (await anon.get("/api/auth/me")).status_code == 401


async def test_owner_login_and_logout(owner):
    me = (await owner.get("/api/auth/me")).json()
    assert me["email"] == OWNER_EMAIL
    assert me["primary_role"] == "owner"
    assert (await owner.post("/api/auth/logout")).status_code == 204
    owner.cookies.clear()
    assert (await owner.get("/api/auth/me")).status_code == 401


async def test_wrong_password_and_lockout(owner):
    async with make_client() as c:
        for _ in range(5):
            r = await c.post("/api/auth/login", json={"username": OWNER_EMAIL, "password": "wrong-pass-1"})
            assert r.status_code == 401
        r = await c.post("/api/auth/login", json={"username": OWNER_EMAIL, "password": OWNER_PASSWORD})
        assert r.status_code == 423  # locked even with the right password


async def test_unknown_user_same_error(anon):
    r = await anon.post("/api/auth/login", json={"username": "nobody@x.example.com", "password": "whatever1"})
    assert r.status_code == 401
    assert r.json()["detail"] == "Incorrect username or password"


async def test_temporary_password_must_be_changed(owner):
    centre = (await owner.post("/api/centres", json={"code": "MUM", "name": "CDAC Mumbai"})).json()
    r = await owner.post(
        "/api/users",
        json={"email": "Fac@CDAC.example.com", "full_name": "Fac", "role": "faculty", "centre_id": centre["id"]},
    )
    assert r.status_code == 201
    temp = r.json()["temporary_password"]
    assert r.json()["user"]["email"] == "fac@cdac.example.com"  # stored lower-case

    async with make_client() as c:
        r = await c.post("/api/auth/login", json={"username": "FAC@cdac.example.com", "password": temp})
        assert r.status_code == 200
        assert r.json()["must_change_password"] is True
        assert (await c.get("/api/dashboard")).status_code == 403
        # Weak and unchanged passwords are refused.
        r = await c.post("/api/auth/change-password", json={"current_password": temp, "new_password": "short"})
        assert r.status_code == 400
        r = await c.post("/api/auth/change-password", json={"current_password": temp, "new_password": temp})
        assert r.status_code == 400
        r = await c.post("/api/auth/change-password", json={"current_password": temp, "new_password": "BetterPass99"})
        assert r.status_code == 200
        assert (await c.get("/api/dashboard")).status_code == 200


async def test_deactivation_ends_session(world, owner):
    lead_id = world["lead_user"]["id"]
    assert (await world["lead"].get("/api/dashboard")).status_code == 200
    r = await owner.patch(f"/api/users/{lead_id}", json={"is_active": False})
    assert r.status_code == 200
    assert (await world["lead"].get("/api/dashboard")).status_code == 401


async def test_password_reset(world, owner):
    lead_id = world["lead_user"]["id"]
    r = await owner.post(f"/api/users/{lead_id}/reset-password")
    assert r.status_code == 200
    temp = r.json()["temporary_password"]
    assert (await world["lead"].get("/api/dashboard")).status_code == 401  # old login ended
    async with make_client() as c:
        r = await c.post("/api/auth/login", json={"username": "lead.ac@cdac.example.com", "password": temp})
        assert r.status_code == 200
        assert r.json()["must_change_password"] is True
