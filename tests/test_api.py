from fastapi.testclient import TestClient


def test_root_and_health(client: TestClient) -> None:
    ui_resp = client.get("/")
    assert ui_resp.status_code == 200
    assert "text/html" in ui_resp.headers["content-type"]
    assert "TaskFlow" in ui_resp.text

    css_resp = client.get("/static/styles.css")
    assert css_resp.status_code == 200
    js_resp = client.get("/static/app.js")
    assert js_resp.status_code == 200

    info_resp = client.get("/api/info")
    assert info_resp.status_code == 200
    assert info_resp.json()["docs"] == "/docs"
    assert info_resp.json()["ui"] == "/"

    health_resp = client.get("/health")
    assert health_resp.status_code == 200
    assert health_resp.json() == {"status": "ok", "database": "connected"}


def test_projects_crud_flow(client: TestClient) -> None:
    create_resp = client.post(
        "/projects",
        json={"name": "  DevOps Lab  ", "description": "Microservice with Docker"},
    )
    assert create_resp.status_code == 201
    project = create_resp.json()
    assert project["name"] == "DevOps Lab"
    assert project["tasks_count"] == 0
    project_id = project["id"]

    list_resp = client.get("/projects")
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 1

    get_resp = client.get(f"/projects/{project_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["tasks"] == []

    patch_resp = client.patch(
        f"/projects/{project_id}",
        json={"description": "Updated description"},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["description"] == "Updated description"

    delete_resp = client.delete(f"/projects/{project_id}")
    assert delete_resp.status_code == 200
    assert delete_resp.json()["id"] == project_id

    missing_resp = client.get(f"/projects/{project_id}")
    assert missing_resp.status_code == 404
    assert missing_resp.json()["error"] == "not_found"


def test_tasks_crud_and_cascade_delete(client: TestClient) -> None:
    proj_id = client.post("/projects", json={"name": "Backend"}).json()["id"]

    t1 = client.post(
        "/tasks",
        json={
            "title": "Write Dockerfile",
            "description": "Use multi-stage build",
            "status": "todo",
            "priority": "high",
            "project_id": proj_id,
        },
    )
    assert t1.status_code == 201
    t1_id = t1.json()["id"]

    t2 = client.post(
        "/tasks",
        json={
            "title": "Configure Compose",
            "status": "done",
            "priority": "medium",
            "project_id": proj_id,
        },
    )
    assert t2.status_code == 201
    t2_id = t2.json()["id"]

    filtered = client.get(f"/tasks?project_id={proj_id}&status=todo")
    assert filtered.status_code == 200
    assert [item["id"] for item in filtered.json()] == [t1_id]

    get_one = client.get(f"/tasks/{t1_id}")
    assert get_one.status_code == 200
    assert get_one.json()["title"] == "Write Dockerfile"

    patch_resp = client.patch(f"/tasks/{t1_id}", json={"status": "in_progress"})
    assert patch_resp.status_code == 200
    assert patch_resp.json()["status"] == "in_progress"

    put_resp = client.put(
        f"/tasks/{t1_id}",
        json={
            "title": "Finalize Dockerfile",
            "description": None,
            "status": "done",
            "priority": "low",
            "project_id": proj_id,
        },
    )
    assert put_resp.status_code == 200
    assert put_resp.json()["title"] == "Finalize Dockerfile"
    assert put_resp.json()["status"] == "done"

    proj_detail = client.get(f"/projects/{proj_id}")
    assert proj_detail.status_code == 200
    assert proj_detail.json()["tasks_count"] == 2
    assert len(proj_detail.json()["tasks"]) == 2

    del_task = client.delete(f"/tasks/{t1_id}")
    assert del_task.status_code == 200

    # Deleting project cascades to remaining task
    del_proj = client.delete(f"/projects/{proj_id}")
    assert del_proj.status_code == 200
    assert client.get(f"/tasks/{t2_id}").status_code == 404


def test_error_handling_for_invalid_inputs(client: TestClient) -> None:
    # 1. Malformed JSON -> 400
    malformed = client.post(
        "/projects",
        content="{invalid json",
        headers={"Content-Type": "application/json"},
    )
    assert malformed.status_code == 400
    assert malformed.json()["error"] == "bad_request"

    # 2. Empty/whitespace name -> 422
    empty_name = client.post("/projects", json={"name": "   "})
    assert empty_name.status_code == 422
    assert empty_name.json()["error"] == "validation_error"
    assert empty_name.json()["details"]

    # 3. Unknown extra field -> 422
    extra_field = client.post("/projects", json={"name": "Alpha", "unknown": 123})
    assert extra_field.status_code == 422
    assert extra_field.json()["error"] == "validation_error"

    # 4. Duplicate project name -> 409
    assert client.post("/projects", json={"name": "Alpha"}).status_code == 201
    dup = client.post("/projects", json={"name": "Alpha"})
    assert dup.status_code == 409
    assert dup.json()["error"] == "conflict"

    # 5. Task referencing nonexistent project -> 404
    missing_proj = client.post(
        "/tasks",
        json={"title": "Orphan task", "project_id": 9999},
    )
    assert missing_proj.status_code == 404
    assert missing_proj.json()["error"] == "not_found"

    # 6. Invalid enum status -> 422
    bad_enum = client.post(
        "/tasks",
        json={"title": "Task", "status": "invalid_status", "project_id": 1},
    )
    assert bad_enum.status_code == 422
    assert bad_enum.json()["error"] == "validation_error"

    # 7. Invalid path parameter type -> 422
    bad_id = client.get("/tasks/not-an-int")
    assert bad_id.status_code == 422
    assert bad_id.json()["error"] == "validation_error"

    # 8. Empty PATCH body and null required field -> 422
    empty_patch = client.patch("/projects/1", json={})
    assert empty_patch.status_code == 422
    assert empty_patch.json()["error"] == "validation_error"

    null_name_patch = client.patch("/projects/1", json={"name": None})
    assert null_name_patch.status_code == 422
    assert null_name_patch.json()["error"] == "validation_error"

    null_title_patch = client.patch("/tasks/1", json={"title": None})
    assert null_title_patch.status_code == 422
    assert null_title_patch.json()["error"] == "validation_error"

    # 9. Wrong field types, out-of-range id, and oversized description -> 422
    wrong_type = client.post("/projects", json={"name": 12345})
    assert wrong_type.status_code == 422
    assert wrong_type.json()["error"] == "validation_error"

    negative_id = client.get("/projects/0")
    assert negative_id.status_code == 422
    assert negative_id.json()["error"] == "validation_error"

    too_long_desc = client.post(
        "/projects",
        json={"name": "LongDesc", "description": "x" * 2001},
    )
    assert too_long_desc.status_code == 422

    # 10. Nonexistent route / method / Swagger docs -> 404 / 405 / 200
    assert client.get("/unknown-route").status_code == 404
    bad_method = client.post("/health")
    assert bad_method.status_code == 405
    assert bad_method.json()["error"] == "http_error"
    assert client.get("/openapi.json").status_code == 200
    assert client.get("/docs").status_code == 200
