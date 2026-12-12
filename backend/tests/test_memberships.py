import threading

from app.models import User
from app.services import membership_service
from app.services.errors import Conflict
from tests.conftest import TestSession


def _join(client, group_id, headers):
    return client.post(f"/api/groups/{group_id}/join", headers=headers)


def _approve(client, group_id, mid, headers):
    return client.post(f"/api/groups/{group_id}/requests/{mid}/approve", headers=headers)


def test_join_creates_pending(client, make_user, make_group):
    alice, bob = make_user("Alice"), make_user("Bob")
    g = make_group(alice)
    r = _join(client, g["id"], bob)
    assert r.status_code == 201
    assert r.json()["status"] == "pending"
    assert r.json()["is_organiser"] is False


def test_duplicate_join_409(client, make_user, make_group):
    alice, bob = make_user("Alice"), make_user("Bob")
    g = make_group(alice)
    assert _join(client, g["id"], bob).status_code == 201
    r = _join(client, g["id"], bob)
    assert r.status_code == 409
    assert r.json() == {"detail": "You already have an active request or membership"}
    # Organiser joining own group is also a duplicate.
    assert _join(client, g["id"], alice).status_code == 409


def test_approve_into_full_group_409(client, make_user, make_group):
    alice, bob, carol = make_user("Alice"), make_user("Bob"), make_user("Carol")
    g = make_group(alice, capacity=2)
    mb = _join(client, g["id"], bob).json()
    mc = _join(client, g["id"], carol).json()
    assert _approve(client, g["id"], mb["id"], alice).status_code == 200
    r = _approve(client, g["id"], mc["id"], alice)
    assert r.status_code == 409
    assert r.json() == {"detail": "Group is full"}
    assert client.get(f"/api/groups/{g['id']}", headers=alice).json()["approved_count"] == 2


def test_join_full_group_409(client, make_user, make_group):
    alice, bob, carol = make_user("Alice"), make_user("Bob"), make_user("Carol")
    g = make_group(alice, capacity=2)
    _approve(client, g["id"], _join(client, g["id"], bob).json()["id"], alice)
    r = _join(client, g["id"], carol)
    assert r.status_code == 409
    assert r.json() == {"detail": "Group is full"}


def test_concurrent_approvals_last_seat(client, make_user, make_group):
    alice, bob, carol = make_user("Alice"), make_user("Bob"), make_user("Carol")
    g = make_group(alice, capacity=2)  # organiser + one free seat
    mids = [_join(client, g["id"], h).json()["id"] for h in (bob, carol)]

    barrier = threading.Barrier(2)
    results: list[str] = []
    lock = threading.Lock()

    def worker(mid: int) -> None:
        # Each thread has its own session and DB connection.
        with TestSession() as db:
            organiser = db.get(User, g["organiser"]["id"])
            barrier.wait()
            try:
                membership_service.approve(db, g["id"], mid, organiser)
                outcome = "ok"
            except Conflict as exc:
                outcome = f"conflict:{exc.detail}"
            except Exception as exc:  # surfaces unexpected errors in the assertion
                outcome = f"error:{exc!r}"
        with lock:
            results.append(outcome)

    threads = [threading.Thread(target=worker, args=(mid,)) for mid in mids]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=30)

    assert sorted(results) == ["conflict:Group is full", "ok"], results
    group = client.get(f"/api/groups/{g['id']}", headers=alice).json()
    assert group["approved_count"] == group["capacity"] == 2


def test_rejoin_after_leaving_reuses_row(client, make_user, make_group):
    alice, bob = make_user("Alice"), make_user("Bob")
    g = make_group(alice)
    first = _join(client, g["id"], bob).json()
    _approve(client, g["id"], first["id"], alice)
    assert client.post(f"/api/groups/{g['id']}/leave", headers=bob).status_code == 204
    assert client.get(f"/api/groups/{g['id']}", headers=bob).json()["my_status"] == "left"
    r = _join(client, g["id"], bob)
    assert r.status_code == 201
    assert r.json()["id"] == first["id"]
    assert r.json()["status"] == "pending"


def test_rejoin_after_reject(client, make_user, make_group):
    alice, bob = make_user("Alice"), make_user("Bob")
    g = make_group(alice)
    m = _join(client, g["id"], bob).json()
    r = client.post(f"/api/groups/{g['id']}/requests/{m['id']}/reject", headers=alice)
    assert r.status_code == 200 and r.json()["status"] == "rejected"
    r = _join(client, g["id"], bob)
    assert r.status_code == 201 and r.json()["id"] == m["id"]


def test_membership_from_other_group_404(client, make_user, make_group):
    alice, bob = make_user("Alice"), make_user("Bob")
    g1, g2 = make_group(alice), make_group(alice)
    m = _join(client, g2["id"], bob).json()
    r = _approve(client, g1["id"], m["id"], alice)
    assert r.status_code == 404
    assert r.json() == {"detail": "Request not found"}
    r = client.post(f"/api/groups/{g1['id']}/requests/{m['id']}/reject", headers=alice)
    assert r.status_code == 404
    # Still pending in its own group.
    assert [x["id"] for x in client.get(f"/api/groups/{g2['id']}/requests", headers=alice).json()] == [m["id"]]


def test_non_organiser_approve_403_before_404(client, make_user, make_group):
    alice, bob, carol = make_user("Alice"), make_user("Bob"), make_user("Carol")
    g = make_group(alice)
    m = _join(client, g["id"], bob).json()
    r = _approve(client, g["id"], m["id"], carol)
    assert r.status_code == 403
    assert r.json() == {"detail": "Only the organiser can do this"}
    # Non-existent request id: still 403 for a non-organiser (organiser check first).
    assert _approve(client, g["id"], 9999, carol).status_code == 403
    assert client.get(f"/api/groups/{g['id']}/requests", headers=carol).status_code == 403


def test_approve_non_pending_409(client, make_user, make_group):
    alice, bob = make_user("Alice"), make_user("Bob")
    g = make_group(alice)
    m = _join(client, g["id"], bob).json()
    assert _approve(client, g["id"], m["id"], alice).status_code == 200
    r = _approve(client, g["id"], m["id"], alice)
    assert r.status_code == 409
    assert r.json() == {"detail": "Request is not pending"}


def test_organiser_leave_409(client, make_user, make_group):
    alice = make_user("Alice")
    g = make_group(alice)
    r = client.post(f"/api/groups/{g['id']}/leave", headers=alice)
    assert r.status_code == 409
    assert r.json() == {"detail": "Organiser cannot leave the group; delete it instead"}


def test_leave_without_membership_409(client, make_user, make_group):
    alice, bob = make_user("Alice"), make_user("Bob")
    g = make_group(alice)
    r = client.post(f"/api/groups/{g['id']}/leave", headers=bob)
    assert r.status_code == 409
    assert r.json() == {"detail": "You are not an active member of this group"}


def test_members_hidden_from_non_members_and_no_emails(client, make_user, make_group):
    alice, bob, carol = make_user("Alice"), make_user("Bob"), make_user("Carol")
    g = make_group(alice)
    m = _join(client, g["id"], bob).json()
    _join(client, g["id"], carol)  # Carol stays pending

    url = f"/api/groups/{g['id']}/members"
    r = client.get(url, headers=carol)
    assert r.status_code == 403
    assert r.json() == {"detail": "Only the organiser and approved members can view members"}

    _approve(client, g["id"], m["id"], alice)
    r = client.get(url, headers=bob)
    assert r.status_code == 200
    members = r.json()
    assert [x["user"]["display_name"] for x in members] == ["Alice", "Bob"]
    assert members[0]["is_organiser"] is True
    assert "@" not in r.text and "email" not in r.text
    assert "password_hash" not in r.text


def test_no_password_hash_or_foreign_email_anywhere(client, make_user, make_group):
    alice, bob = make_user("Alice"), make_user("Bob")
    g = make_group(alice)
    _join(client, g["id"], bob)
    for url in ["/api/groups", f"/api/groups/{g['id']}", f"/api/groups/{g['id']}/requests", "/api/me/groups"]:
        r = client.get(url, headers=alice)
        assert r.status_code == 200, url
        assert "password_hash" not in r.text, url
        assert "bob@example.com" not in r.text, url


def test_me_groups_all_statuses(client, make_user, make_group):
    alice, bob = make_user("Alice"), make_user("Bob")
    g1, g2 = make_group(alice), make_group(alice)
    _join(client, g1["id"], bob)
    m2 = _join(client, g2["id"], bob).json()
    client.post(f"/api/groups/{g2['id']}/requests/{m2['id']}/reject", headers=alice)
    r = client.get("/api/me/groups", headers=bob)
    assert {x["id"]: x["my_status"] for x in r.json()} == {g1["id"]: "pending", g2["id"]: "rejected"}
