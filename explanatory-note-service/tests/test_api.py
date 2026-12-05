from app.schemas import STUDENT_EXAMPLE


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_fields_schema_for_gui(client):
    data = client.get("/assignment-sheets/fields").json()
    assert "year" in data["system"]
    assert "project_system_name" in data["student"]
    assert data["student"]["project_system_name"]["max_chars"] == 90
    assert data["student"]["note_sections"]["min_rows"] == 3


def test_system_patch_changes_revision_and_output(client, out_dir):
    before = client.get("/assignment-sheets/system").json()
    response = client.patch("/assignment-sheets/system", json={"year": "2027"})
    assert response.status_code == 200
    after = response.json()
    assert after["values"]["year"] == "2027"
    assert after["revision"] == before["revision"] + 1

    generated = client.post("/assignment-sheets/generate", json=STUDENT_EXAMPLE)
    assert generated.status_code == 200
    assert generated.json()["system_revision"] == after["revision"]
    assert "2027" in (out_dir / "course_title.tex").read_text("utf-8")


def test_system_put_replaces_values(client):
    response = client.put("/assignment-sheets/system", json={"year": "2030"})
    assert response.status_code == 422
    assert any("не задано в system" in error for error in response.json()["detail"]["errors"])


def test_system_rejects_student_fields(client):
    response = client.patch(
        "/assignment-sheets/system", json={"project_system_name": "x"}
    )
    assert response.status_code == 422
    assert any("поле студента" in error for error in response.json()["detail"]["errors"])


def test_system_int_is_coerced(client):
    response = client.patch("/assignment-sheets/system", json={"note_blank_rows": "3"})
    assert response.status_code == 200
    assert response.json()["values"]["note_blank_rows"] == 3


def test_too_many_prefixes_are_rejected(client):
    response = client.patch(
        "/assignment-sheets/system",
        json={"note_section_prefixes": [f"Раздел {i}" for i in range(11)]},
    )
    assert response.status_code == 422
    assert any("префиксов" in error for error in response.json()["detail"]["errors"])


def test_generate_and_download(client):
    response = client.post("/assignment-sheets/generate", json=STUDENT_EXAMPLE)
    assert response.status_code == 200
    files = response.json()["files"]
    assert [file["name"] for file in files] == ["course_task.tex", "course_title.tex"]

    listing = client.get("/assignment-sheets/files").json()["files"]
    assert len(listing) == 2

    downloaded = client.get("/assignment-sheets/files/course_task.tex")
    assert downloaded.status_code == 200
    assert downloaded.headers["content-type"].startswith("application/x-tex")
    assert client.get("/assignment-sheets/files/unknown.tex").status_code == 404


def test_validation_errors_keep_cli_wording(client):
    response = client.post("/assignment-sheets/generate", json={})
    assert response.status_code == 422
    errors = response.json()["detail"]["errors"]
    assert "'project_system_name': обязательное поле не заполнено" in errors

    response = client.post(
        "/assignment-sheets/generate", json={**STUDENT_EXAMPLE, "year": "2026"}
    )
    assert response.status_code == 422
    assert any("системное поле" in error for error in response.json()["detail"]["errors"])


def test_openapi_groups_endpoints_by_resource(client):
    schema = client.get("/openapi.json").json()
    tags = {
        tag
        for path in schema["paths"].values()
        for operation in path.values()
        for tag in operation.get("tags", [])
    }
    assert {
        "service",
        "assignment-sheets",
        "assignment-sheets / fields",
        "assignment-sheets / system",
        "assignment-sheets / generation",
        "assignment-sheets / files",
        "notes",
        "rules",
    } <= tags
