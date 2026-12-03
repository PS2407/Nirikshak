async def test_batch_gets_course_modules(world):
    batch = world["ac_batch"]
    assert [o["module_code"] for o in batch["offerings"]] == ["JAVA", "DBMS"]
    assert batch["mode"] == "online"


async def test_new_module_added_to_existing_batches(world, owner):
    r = await owner.post(
        f"/api/courses/{world['ac']['id']}/modules", json={"code": "WEB", "name": "Web", "sequence": 3}
    )
    assert r.status_code == 201
    detail = (await owner.get(f"/api/batches/{world['ac_batch']['id']}")).json()
    assert [o["module_code"] for o in detail["offerings"]] == ["JAVA", "DBMS", "WEB"]


async def test_duplicates_rejected(world, owner):
    assert (await owner.post("/api/centres", json={"code": "mum", "name": "Again"})).status_code == 409
    assert (await owner.post("/api/courses", json={"code": "pgcp-ac", "name": "Again"})).status_code == 409
    r = await owner.post(f"/api/courses/{world['ac']['id']}/modules", json={"code": "java", "name": "Again"})
    assert r.status_code == 409
    r = await owner.post(
        "/api/batches",
        json={
            "centre_id": world["centre"]["id"],
            "course_id": world["ac"]["id"],
            "name": "Feb 2026",
            "mode": "online",
            "start_date": "2026-02-01",
        },
    )
    assert r.status_code == 409


async def test_batch_dates_validated(world, owner):
    r = await owner.post(
        "/api/batches",
        json={
            "centre_id": world["centre"]["id"],
            "course_id": world["ac"]["id"],
            "name": "Aug 2026",
            "mode": "online",
            "start_date": "2026-08-01",
            "end_date": "2026-07-01",
        },
    )
    assert r.status_code == 422
    java = world["java"]
    r = await owner.patch(f"/api/offerings/{java['id']}", json={"start_date": "2026-03-10", "end_date": "2026-03-01"})
    assert r.status_code == 422


async def test_only_owner_edits_catalogue(world):
    for role in ("director", "lead", "faculty", "student"):
        c = world[role]
        assert (await c.post("/api/courses", json={"code": "X", "name": "X"})).status_code == 403
        assert (await c.post("/api/centres", json={"code": "X", "name": "X"})).status_code == 403


async def test_one_module_lead_per_course(world, owner):
    r = await owner.post(
        "/api/users",
        json={
            "email": "lead2@cdac.example.com",
            "full_name": "Second Lead",
            "role": "module_lead",
            "centre_id": world["centre"]["id"],
            "course_id": world["ac"]["id"],
        },
    )
    assert r.status_code == 409
    # But the same course at another centre can have its own lead.
    r = await owner.post(
        "/api/users",
        json={
            "email": "lead.pune@cdac.example.com",
            "full_name": "Pune Lead",
            "role": "module_lead",
            "centre_id": world["other_centre"]["id"],
            "course_id": world["ac"]["id"],
        },
    )
    assert r.status_code == 201


async def test_module_lead_can_also_teach(world, owner):
    lead_id = world["lead_user"]["id"]
    r = await owner.post(f"/api/users/{lead_id}/roles", json={"role": "faculty", "centre_id": world["centre"]["id"]})
    assert r.status_code == 201
    assert {x["role"] for x in r.json()["roles"]} == {"module_lead", "faculty"}
    dbms = next(o for o in world["ac_batch"]["offerings"] if o["module_code"] == "DBMS")
    r = await world["lead"].put(f"/api/offerings/{dbms['id']}/faculty", json={"user_ids": [lead_id]})
    assert r.status_code == 200
    dash = (await world["lead"].get("/api/dashboard")).json()
    assert [t["module_code"] for t in dash["teaching"]] == ["DBMS"]


async def test_faculty_must_belong_to_centre(world, owner):
    pune_fac = (
        await owner.post(
            "/api/users",
            json={
                "email": "pf@cdac.example.com",
                "full_name": "Pune Faculty",
                "role": "faculty",
                "centre_id": world["other_centre"]["id"],
            },
        )
    ).json()["user"]
    r = await owner.put(f"/api/offerings/{world['java']['id']}/faculty", json={"user_ids": [pune_fac["id"]]})
    assert r.status_code == 400


async def test_role_scope_validation(world, owner):
    base = {"full_name": "X"}
    r = await owner.post("/api/users", json={**base, "email": "a@x.example.com", "role": "director"})
    assert r.status_code == 400  # director needs a centre
    r = await owner.post(
        "/api/users",
        json={
            **base,
            "email": "b@x.example.com",
            "role": "faculty",
            "centre_id": world["centre"]["id"],
            "course_id": world["ac"]["id"],
        },
    )
    assert r.status_code == 400  # faculty is not course-scoped
    r = await owner.post(
        "/api/users", json={**base, "email": "c@x.example.com", "role": "student", "centre_id": world["centre"]["id"]}
    )
    assert r.status_code == 400  # students are added through batches


async def test_cannot_remove_last_owner(owner):
    me = (await owner.get("/api/auth/me")).json()
    owner_role = me["roles"][0]["id"]
    r = await owner.delete(f"/api/users/{me['id']}/roles/{owner_role}")
    assert r.status_code == 400
