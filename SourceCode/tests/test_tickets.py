"""Normal API tests (assignment section 12.1) plus extra negative cases."""
import pytest

from conftest import PASSWORD

TICKET = {"title": "Unable to access email", "description": "Access error.",
          "category": "Technical", "priority": "Medium"}
USER = {"name": "Asha Rao", "email": "asha@example.com", "password": PASSWORD}


@pytest.fixture
def user(make_client):
    return make_client("asha@example.com")


@pytest.fixture
def ticket_id(user):
    return user.post("/tickets", json=TICKET).json()["id"]


def test_registration_hides_password_and_ignores_admin_role(make_client):
    response = make_client().post("/register", json=dict(USER, role="admin"))
    assert response.status_code == 201
    assert response.json()["role"] == "user"
    assert "password" not in response.json()


def test_duplicate_email(make_client):
    client = make_client()
    client.post("/register", json=USER)
    assert client.post("/register", json=USER).status_code == 409


@pytest.mark.parametrize("change", [{"email": "asha.example.com"}, {"name": "  "},
                                    {"password": "short"}])
def test_invalid_registration(make_client, change):
    assert make_client().post("/register", json=dict(USER, **change)).status_code == 422


def test_successful_login(user):
    assert user.get("/dashboard").status_code == 200


@pytest.mark.parametrize("email,password", [("asha@example.com", "WrongPassword"),
                                            ("unknown@example.com", PASSWORD)])
def test_failed_login(make_client, user, email, password):
    response = make_client().post("/login", json={"email": email, "password": password})
    assert response.status_code == 401


def test_create_ticket(user):
    response = user.post("/tickets", json=TICKET)
    assert response.status_code == 201
    assert response.json()["status"] == "Open"


@pytest.mark.parametrize("change", [{"title": ""}, {"description": ""},
                                    {"priority": "Urgent"}, {"category": "Accounts"}])
def test_invalid_ticket(user, change):
    assert user.post("/tickets", json=dict(TICKET, **change)).status_code == 422


def test_list_own_tickets_and_cache_invalidation(make_client, user):
    assert user.get("/tickets").json() == []
    user.post("/tickets", json=TICKET)
    assert len(user.get("/tickets").json()) == 1
    assert make_client("other@example.com").get("/tickets").json() == []


def test_get_one_ticket(user, ticket_id):
    assert user.get("/tickets/%s" % ticket_id).json()["title"] == TICKET["title"]


def test_put(user, ticket_id):
    response = user.put("/tickets/%s" % ticket_id, json=dict(TICKET, priority="High"))
    assert response.status_code == 200
    assert response.json()["priority"] == "High"


def test_patch_keeps_other_fields(user, ticket_id):
    body = user.patch("/tickets/%s" % ticket_id, json={"priority": "High"}).json()
    assert body["priority"] == "High"
    assert body["title"] == TICKET["title"]


def test_delete(user, ticket_id):
    assert user.delete("/tickets/%s" % ticket_id).status_code == 200
    assert user.get("/tickets/%s" % ticket_id).status_code == 404


@pytest.mark.parametrize("method", ["get", "delete"])
def test_missing_ticket(user, method):
    assert getattr(user, method)("/tickets/999").status_code == 404


@pytest.mark.parametrize("path", ["/dashboard", "/tickets", "/admin/dashboard"])
def test_without_login(make_client, path):
    assert make_client().get(path).status_code == 401


def test_other_users_ticket(make_client, ticket_id):
    other = make_client("other@example.com")
    url = "/tickets/%s" % ticket_id
    assert other.get(url).status_code == 403
    assert other.patch(url, json={"priority": "Low"}).status_code == 403
    assert other.delete(url).status_code == 403


def test_user_cannot_use_admin_endpoints(user, ticket_id):
    assert user.get("/admin/users").status_code == 403
    response = user.patch("/admin/tickets/%s" % ticket_id, json={"status": "Closed"})
    assert response.status_code == 403


def test_admin_endpoints(make_client, user, ticket_id):
    admin = make_client("admin@example.com", "admin")
    for path in ("/admin/dashboard", "/admin/users", "/admin/tickets"):
        assert admin.get(path).status_code == 200
    response = admin.patch("/admin/tickets/%s" % ticket_id,
                           json={"status": "In Progress", "priority": "High"})
    assert response.json()["status"] == "In Progress"
    assert user.get("/tickets").json()[0]["status"] == "In Progress"
    assert admin.delete("/tickets/%s" % ticket_id).status_code == 200


def test_logout_blocks_access(user):
    assert user.post("/logout").status_code == 200
    assert user.get("/tickets").status_code == 401
