import pytest
from fastapi.testclient import TestClient

from backend.main import create_app

CREATE_STUDENTS = (
    "CREATE TABLE students "
    "(id INTEGER PRIMARY KEY, name TEXT, gpa FLOAT, active BOOLEAN);"
)

INSERT_STUDENTS = (
    "INSERT INTO students (name, gpa, active) VALUES "
    "('ananya', 9.1, TRUE), ('rahul', 7.5, FALSE), ('meera', 8.8, TRUE);"
)


@pytest.fixture
def client(tmp_path):
    app = create_app(tmp_path)
    with TestClient(app) as test_client:
        yield test_client


def seed(client) -> None:
    assert client.post("/api/query", json={"sql": CREATE_STUDENTS}).status_code == 200
    assert client.post("/api/query", json={"sql": INSERT_STUDENTS}).status_code == 200


def test_health(client):
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "tables": 0}


def test_create_insert_and_select(client):
    create = client.post("/api/query", json={"sql": CREATE_STUDENTS})
    insert = client.post("/api/query", json={"sql": INSERT_STUDENTS})
    select = client.post(
        "/api/query", json={"sql": "SELECT name FROM students ORDER BY name;"}
    )

    assert create.status_code == 200
    assert create.json()["statement_type"] == "CREATE"
    assert insert.json()["row_count"] == 3

    body = select.json()
    assert body["ok"] is True
    assert body["statement_type"] == "SELECT"
    assert body["columns"] == ["name"]
    assert [row["name"] for row in body["rows"]] == [
        "ananya",
        "meera",
        "rahul",
    ]


def test_query_response_includes_execution_details(client):
    seed(client)

    response = client.post(
        "/api/query", json={"sql": "SELECT name FROM students WHERE id = 2;"}
    )

    execution = response.json()["execution"]
    assert execution["index_used"] == "PRIMARY KEY (id)"
    assert execution["rows_scanned"] == 1
    assert execution["duration_ms"] >= 0
    assert execution["plan_steps"]


def test_tables_endpoint(client):
    seed(client)

    response = client.get("/api/tables")

    assert response.status_code == 200
    assert response.json() == [
        {"name": "students", "row_count": 3, "column_count": 4}
    ]


def test_schema_endpoint(client):
    seed(client)

    response = client.get("/api/tables/students")

    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "students"
    assert body["row_count"] == 3
    assert body["columns"][0] == {
        "name": "id",
        "type": "INTEGER",
        "primary_key": True,
    }


def test_rows_endpoint_supports_pagination(client):
    seed(client)

    response = client.get("/api/tables/students/rows?limit=2&offset=1")

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 3
    assert body["limit"] == 2
    assert body["offset"] == 1
    assert body["columns"] == ["id", "name", "gpa", "active"]
    assert [row["name"] for row in body["rows"]] == ["rahul", "meera"]


def test_sql_error_returns_structured_400(client):
    response = client.post(
        "/api/query", json={"sql": "SELECT * FROM missing;"}
    )

    assert response.status_code == 400
    body = response.json()
    assert body["ok"] is False
    assert body["error"]["code"] == "TABLE_NOT_FOUND"


def test_syntax_error_returns_structured_400(client):
    response = client.post("/api/query", json={"sql": "SELECT"})

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "SYNTAX_ERROR"


def test_unknown_table_returns_404(client):
    assert client.get("/api/tables/missing").status_code == 404
    assert client.get("/api/tables/missing/rows").status_code == 404


def test_empty_sql_is_rejected(client):
    response = client.post("/api/query", json={"sql": ""})

    assert response.status_code == 422


def test_invalid_pagination_is_rejected(client):
    seed(client)

    assert client.get("/api/tables/students/rows?limit=0").status_code == 422
    assert client.get("/api/tables/students/rows?offset=-1").status_code == 422
