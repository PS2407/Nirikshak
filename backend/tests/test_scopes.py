"""Each role sees and changes only what is inside its scope."""


def ids(rows):  # noqa: ANN001, ANN201
    return {r["id"] for r in rows}


async def test_batch_visibility(world):
    ac, bda = world["ac_batch"]["id"], world["bda_batch"]["id"]
    assert ids((await world["director"].get("/api/batches")).json()) == {ac, bda}
    assert ids((await world["lead"].get("/api/batches")).json()) == {ac}
    assert ids((await world["faculty"].get("/api/batches")).json()) == {ac}
    assert ids((await world["other_faculty"].get("/api/batches")).json()) == set()
    assert ids((await world["student"].get("/api/batches")).json()) == {ac}

    # Outside scope looks like it does not exist.
    assert (await world["lead"].get(f"/api/batches/{bda}")).status_code == 404
    assert (await world["other_faculty"].get(f"/api/batches/{ac}")).status_code == 404


async def test_can_manage_flag(world):
    ac = world["ac_batch"]["id"]
    assert (await world["lead"].get(f"/api/batches/{ac}")).json()["can_manage"] is True
    assert (await world["director"].get(f"/api/batches/{ac}")).json()["can_manage"] is False
    assert (await world["faculty"].get(f"/api/batches/{ac}")).json()["can_manage"] is False


async def test_module_lead_creates_batches_only_for_own_course(world):
    payload = {"centre_id": world["centre"]["id"], "name": "Aug 2026", "mode": "online", "start_date": "2026-08-01"}
    r = await world["lead"].post("/api/batches", json={**payload, "course_id": world["ac"]["id"]})
    assert r.status_code == 201
    r = await world["lead"].post("/api/batches", json={**payload, "course_id": world["bda"]["id"]})
    assert r.status_code == 403
    r = await world["director"].post("/api/batches", json={**payload, "course_id": world["bda"]["id"]})
    assert r.status_code == 403


async def test_who_can_add_students(world):
    student = {"prn": "250099", "full_name": "New Student", "email": "new@student.example.com"}
    ac, bda = world["ac_batch"]["id"], world["bda_batch"]["id"]
    assert (await world["lead"].post(f"/api/batches/{ac}/students", json=student)).status_code == 201
    assert (await world["lead"].post(f"/api/batches/{bda}/students", json=student)).status_code == 404
    assert (await world["director"].post(f"/api/batches/{ac}/students", json=student)).status_code == 403
    assert (await world["faculty"].post(f"/api/batches/{ac}/students", json=student)).status_code == 403


async def test_student_listing(world):
    ac = world["ac_batch"]["id"]
    rows = (await world["faculty"].get(f"/api/batches/{ac}/students")).json()
    assert [r["prn"] for r in rows] == ["250001"]
    assert (await world["student"].get(f"/api/batches/{ac}/students")).status_code == 403


async def test_user_listing_scopes(world):
    assert (await world["student"].get("/api/users")).status_code == 403
    emails = {u["email"] for u in (await world["faculty"].get("/api/users")).json()}
    assert emails == {"asha@student.example.com"}
    lead_emails = {u["email"] for u in (await world["lead"].get("/api/users")).json()}
    assert "asha@student.example.com" in lead_emails and "faculty@cdac.example.com" in lead_emails
    assert "director@cdac.example.com" not in lead_emails


async def test_lead_manages_only_own_students(world, owner):
    ac = world["ac_batch"]["id"]
    bda = world["bda_batch"]["id"]
    asha = (await world["lead"].get(f"/api/batches/{ac}/students")).json()[0]
    assert (await world["lead"].post(f"/api/users/{asha['user_id']}/reset-password")).status_code == 200

    r = await owner.post(
        f"/api/batches/{bda}/students", json={"prn": "250500", "full_name": "Ravi", "email": "ravi@student.example.com"}
    )
    ravi_id = r.json()["user"]["id"]
    assert (await world["lead"].post(f"/api/users/{ravi_id}/reset-password")).status_code == 403
    # Staff accounts are managed by the owner only.
    fac_id = world["faculty_user"]["id"]
    assert (await world["lead"].patch(f"/api/users/{fac_id}", json={"is_active": False})).status_code == 403


async def test_dashboards(world):
    d = (await world["director"].get("/api/dashboard")).json()
    labels = {s["label"]: s["value"] for s in d["stats"]}
    assert labels["Active batches"] == 2 and labels["Students"] == 1 and labels["Faculty"] == 2
    assert any("without faculty" in a for a in d["alerts"])

    f = (await world["faculty"].get("/api/dashboard")).json()
    assert [(t["module_code"], t["student_count"]) for t in f["teaching"]] == [("JAVA", 1)]

    s = (await world["student"].get("/api/dashboard")).json()
    assert s["primary_role"] == "student"
    batch = s["my_batches"][0]
    assert batch["course_code"] == "PGCP-AC"
    assert [(m["module_code"], m["faculty"]) for m in batch["modules"]] == [("JAVA", ["faculty"]), ("DBMS", [])]


async def test_enrol_existing_student_in_second_batch(world, owner):
    # A student repeating or moving batch keeps one account.
    r = await owner.post(
        "/api/batches",
        json={
            "centre_id": world["centre"]["id"],
            "course_id": world["ac"]["id"],
            "name": "Aug 2026",
            "mode": "online",
            "start_date": "2026-08-01",
        },
    )
    new_batch = r.json()["id"]
    r = await owner.post(
        f"/api/batches/{new_batch}/students",
        json={"prn": "250001", "full_name": "Asha Student", "email": "asha@student.example.com"},
    )
    assert r.status_code == 201
    assert r.json()["temporary_password"] is None
    # Mismatched PRN and email are refused.
    r = await owner.post(
        f"/api/batches/{new_batch}/students",
        json={"prn": "999999", "full_name": "Asha", "email": "asha@student.example.com"},
    )
    assert r.status_code == 409


async def test_withdraw_student(world):
    ac = world["ac_batch"]["id"]
    asha = (await world["lead"].get(f"/api/batches/{ac}/students")).json()[0]
    r = await world["lead"].patch(f"/api/batches/{ac}/students/{asha['user_id']}", params={"status": "withdrawn"})
    assert r.status_code == 200 and r.json()["enrollment_status"] == "withdrawn"
    assert (await world["student"].get("/api/batches")).json() == []
