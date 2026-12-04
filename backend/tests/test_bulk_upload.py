import io

from openpyxl import Workbook, load_workbook

from tests.conftest import make_client


def sheet(rows, header=("PRN", "Full Name", "Email", "Phone")) -> bytes:  # noqa: ANN001
    wb = Workbook()
    ws = wb.active
    ws.append(list(header))
    for row in rows:
        ws.append(list(row))
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


async def upload(client, batch_id, content, dry_run=False):  # noqa: ANN001, ANN201
    return await client.post(
        f"/api/batches/{batch_id}/students/bulk",
        params={"dry_run": str(dry_run).lower()},
        files={"file": ("students.xlsx", content, XLSX)},
    )


ROWS = [
    (250101, "Rahul Sharma", "rahul@student.example.com", 9800000001),  # numbers as Excel stores them
    ("250102", "Priya Nair", "PRIYA@Student.example.com", ""),
    ("", "No PRN", "noprn@student.example.com", ""),
    ("250104", "Bad Email", "not-an-email", ""),
    ("250102", "Duplicate PRN", "dup@student.example.com", ""),
    (None, None, None, None),  # blank line is skipped
    ("250001", "Asha Student", "asha@student.example.com", ""),  # already enrolled in the world fixture
]


async def test_dry_run_saves_nothing(world):
    batch = world["ac_batch"]["id"]
    r = await upload(world["lead"], batch, sheet(ROWS), dry_run=True)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["dry_run"] is True
    assert body["total_rows"] == 6
    assert body["created"] == 2
    assert body["already_enrolled"] == 1
    assert body["credentials"] == []
    assert [e["row"] for e in body["errors"]] == [4, 5, 6]
    students = (await world["lead"].get(f"/api/batches/{batch}/students")).json()
    assert len(students) == 1


async def test_upload_creates_accounts(world):
    batch = world["ac_batch"]["id"]
    r = await upload(world["lead"], batch, sheet(ROWS))
    body = r.json()
    assert body["created"] == 2
    creds = {c["prn"]: c for c in body["credentials"]}
    assert set(creds) == {"250101", "250102"}
    assert creds["250102"]["email"] == "priya@student.example.com"

    students = (await world["lead"].get(f"/api/batches/{batch}/students")).json()
    assert {s["prn"] for s in students} == {"250001", "250101", "250102"}
    assert next(s for s in students if s["prn"] == "250101")["phone"] == "9800000001"

    # The new student can log in with their PRN and temporary password.
    async with make_client() as c:
        r = await c.post(
            "/api/auth/login", json={"username": "250101", "password": creds["250101"]["temporary_password"]}
        )
        assert r.status_code == 200
        assert r.json()["must_change_password"] is True

    # Uploading the same file again changes nothing.
    again = (await upload(world["lead"], batch, sheet(ROWS))).json()
    assert again["created"] == 0 and again["already_enrolled"] == 3


async def test_header_aliases_and_missing_columns(world):
    batch = world["ac_batch"]["id"]
    r = await upload(
        world["lead"], batch, sheet([("250201", "A", "a@s.example.com")], header=("Roll No", "Name", "Email ID"))
    )
    assert r.status_code == 200 and r.json()["created"] == 1
    r = await upload(world["lead"], batch, sheet([("A", "a@s.example.com")], header=("Name", "Email")))
    assert r.status_code == 422
    detail = r.json()["detail"]
    assert "PRN" in detail and "'Name'" in detail  # says what is missing and what was found


async def test_cdac_style_sheet(world):
    """The layout CDAC uses: serial numbers, an institute and a personal email, an empty extra column."""
    header = (
        "Sr. No.",
        "Student PRN",
        "Student Name",
        "Contact Number",
        "Student Email Address (cmaug26 one)",
        "Student Personal Email ID",
        "Column 1",
    )
    rows = [
        (1, 260840320001, "Test Student One", 9800000011, "one.test.cmaug26@example.com", "one.home@example.com", None),
        (2, 260840320002, "Test Student Two", 9800000012, "two.test.cmaug26@example.com", "two.home@example.com", None),
    ]
    r = await upload(world["lead"], world["ac_batch"]["id"], sheet(rows, header=header), dry_run=True)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["created"] == 2 and body["errors"] == []
    assert body["columns"] == {
        "prn": "Student PRN",
        "full_name": "Student Name",
        "email": "Student Email Address (cmaug26 one)",  # institute email, not the personal one
        "phone": "Contact Number",
    }


async def test_parent_columns_ignored(world):
    header = ("PRN", "Father Name", "Student Name", "Parent Contact", "Mobile", "Email")
    rows = [("260840320003", "Parent", "Real Student", "9811111111", "9822222222", "s3@example.com")]
    body = (await upload(world["lead"], world["ac_batch"]["id"], sheet(rows, header=header))).json()
    assert body["columns"]["full_name"] == "Student Name"
    assert body["columns"]["phone"] == "Mobile"
    students = (await world["lead"].get(f"/api/batches/{world['ac_batch']['id']}/students")).json()
    new = next(s for s in students if s["prn"] == "260840320003")
    assert new["full_name"] == "Real Student" and new["phone"] == "9822222222"


async def test_not_an_excel_file(world):
    r = await world["lead"].post(
        f"/api/batches/{world['ac_batch']['id']}/students/bulk",
        files={"file": ("students.xlsx", b"PRN,Name\n1,A", XLSX)},
    )
    assert r.status_code == 422


async def test_only_managers_can_upload(world):
    content = sheet(ROWS[:1])
    assert (await upload(world["faculty"], world["ac_batch"]["id"], content)).status_code == 403
    assert (await upload(world["director"], world["ac_batch"]["id"], content)).status_code == 403
    assert (await upload(world["lead"], world["bda_batch"]["id"], content)).status_code == 404


async def test_template_download(world):
    r = await world["lead"].get("/api/students/template.xlsx")
    assert r.status_code == 200
    wb = load_workbook(io.BytesIO(r.content))
    assert [c.value for c in wb.active[1]] == ["PRN", "Full Name", "Email", "Phone"]
    assert (await world["student"].get("/api/students/template.xlsx")).status_code == 403
