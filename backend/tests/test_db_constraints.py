"""Database constraints hit directly through a session on the test engine (no API, no Pydantic)."""

import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError

from app.models import Membership, StudyGroup, User
from tests.conftest import TestSession


@pytest.fixture
def db():
    with TestSession() as session:
        yield session


def _user(db, email="alice@example.com") -> User:
    u = User(email=email, display_name="Alice", password_hash="x")
    db.add(u)
    db.commit()
    return u


def _group(db, organiser: User, capacity=5) -> StudyGroup:
    g = StudyGroup(organiser_id=organiser.id, title="Calc", subject="Math", capacity=capacity)
    db.add(g)
    db.commit()
    return g


def _expect_violation(db, obj, constraint: str) -> None:
    db.add(obj)
    with pytest.raises(IntegrityError) as exc:
        db.commit()
    db.rollback()
    assert exc.value.orig.diag.constraint_name == constraint


def test_duplicate_membership_unique(db):
    alice = _user(db)
    g = _group(db, alice)
    db.add(Membership(group_id=g.id, user_id=alice.id, status="approved"))
    db.commit()
    _expect_violation(db, Membership(group_id=g.id, user_id=alice.id, status="pending"), "uq_memberships_group_id_user_id")


@pytest.mark.parametrize("capacity", [1, 51])
def test_capacity_range_check(db, capacity):
    alice = _user(db)
    bad = StudyGroup(organiser_id=alice.id, title="Calc", subject="Math", capacity=capacity)
    _expect_violation(db, bad, "ck_study_groups_capacity_range")


def test_membership_status_check(db):
    alice = _user(db)
    g = _group(db, alice)
    _expect_violation(db, Membership(group_id=g.id, user_id=alice.id, status="banned"), "ck_memberships_status")


def test_duplicate_email_unique(db):
    _user(db)
    _expect_violation(db, User(email="alice@example.com", display_name="Other", password_hash="x"), "uq_users_email")


def test_delete_group_cascades_memberships(db):
    alice, bob = _user(db), _user(db, "bob@example.com")
    g = _group(db, alice)
    db.add_all([Membership(group_id=g.id, user_id=u.id, status="approved") for u in (alice, bob)])
    db.commit()
    # Core DELETE bypasses ORM cascades, so only the DB's ON DELETE CASCADE can remove the rows.
    db.execute(delete(StudyGroup).where(StudyGroup.id == g.id))
    db.commit()
    assert db.scalar(select(func.count()).select_from(Membership).where(Membership.group_id == g.id)) == 0
