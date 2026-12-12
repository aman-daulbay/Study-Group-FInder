def test_create_group_counts_organiser(client, make_user, make_group):
    alice = make_user("Alice")
    g = make_group(alice, capacity=4)
    assert g["approved_count"] == 1
    assert g["my_status"] == "approved"
    assert g["is_organiser"] is True
    assert g["organiser"]["display_name"] == "Alice"
    assert set(g["organiser"]) == {"id", "display_name"}  # no email


def test_patch_other_users_group_403(client, make_user, make_group):
    alice, bob = make_user("Alice"), make_user("Bob")
    g = make_group(alice)
    r = client.patch(f"/api/groups/{g['id']}", json={"title": "Hijacked"}, headers=bob)
    assert r.status_code == 403
    assert r.json() == {"detail": "Only the organiser can do this"}
    r = client.delete(f"/api/groups/{g['id']}", headers=bob)
    assert r.status_code == 403
    assert client.get(f"/api/groups/{g['id']}", headers=alice).json()["title"] == "Calculus prep"


def test_create_group_capacity_1_422(client, make_user):
    alice = make_user("Alice")
    r = client.post("/api/groups", json={"title": "Calc", "subject": "Math", "capacity": 1}, headers=alice)
    assert r.status_code == 422
    assert r.json()["detail"][0]["loc"] == ["body", "capacity"]


def test_create_group_short_title_422(client, make_user):
    alice = make_user("Alice")
    r = client.post("/api/groups", json={"title": "  ab  ", "subject": "Math", "capacity": 3}, headers=alice)
    assert r.status_code == 422


def test_patch_null_422(client, make_user, make_group):
    alice = make_user("Alice")
    g = make_group(alice)
    r = client.patch(f"/api/groups/{g['id']}", json={"title": None}, headers=alice)
    assert r.status_code == 422


def test_non_integer_id_422(client, make_user):
    alice = make_user("Alice")
    assert client.get("/api/groups/abc", headers=alice).status_code == 422


def test_unknown_group_404(client, make_user):
    alice = make_user("Alice")
    r = client.get("/api/groups/9999", headers=alice)
    assert r.status_code == 404
    assert r.json() == {"detail": "Group not found"}


def test_subject_filter_case_insensitive(client, make_user, make_group):
    alice = make_user("Alice")
    make_group(alice, subject="Mathematics")
    make_group(alice, subject="Physics")
    r = client.get("/api/groups", params={"subject": "  mathematics "}, headers=alice)
    assert r.status_code == 200
    assert [g["subject"] for g in r.json()] == ["Mathematics"]
    assert len(client.get("/api/groups", params={"subject": ""}, headers=alice).json()) == 2


def test_capacity_below_approved_count_409(client, make_user, make_group):
    alice, bob = make_user("Alice"), make_user("Bob")
    g = make_group(alice, capacity=3)
    m = client.post(f"/api/groups/{g['id']}/join", headers=bob).json()
    client.post(f"/api/groups/{g['id']}/requests/{m['id']}/approve", headers=alice)
    # approved_count is 2 (organiser + Bob)
    r = client.patch(f"/api/groups/{g['id']}", json={"capacity": 2}, headers=alice)
    assert r.status_code == 200
    r = client.patch(f"/api/groups/{g['id']}", json={"capacity": 50}, headers=alice)
    assert r.status_code == 200
    # Lower than 2 is a 422 by schema, so test 409 with 3 members and capacity 2.
    carol = make_user("Carol")
    m = client.post(f"/api/groups/{g['id']}/join", headers=carol).json()
    client.post(f"/api/groups/{g['id']}/requests/{m['id']}/approve", headers=alice)
    r = client.patch(f"/api/groups/{g['id']}", json={"capacity": 2}, headers=alice)
    assert r.status_code == 409
    assert r.json() == {"detail": "Capacity cannot be below the number of approved members"}
    assert client.get(f"/api/groups/{g['id']}", headers=alice).json()["capacity"] == 50


def test_delete_group_204(client, make_user, make_group):
    alice = make_user("Alice")
    g = make_group(alice)
    assert client.delete(f"/api/groups/{g['id']}", headers=alice).status_code == 204
    assert client.get(f"/api/groups/{g['id']}", headers=alice).status_code == 404
