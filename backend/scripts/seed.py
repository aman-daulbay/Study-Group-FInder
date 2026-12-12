"""Demo data for local development. Run from backend/: uv run python -m scripts.seed

WARNING: truncates users, study_groups and memberships first.
All users are fictional; the shared password "password123" is for the demo only.
"""

from argon2 import PasswordHasher
from sqlalchemy import func, select, text

from app.core.db import SessionLocal
from app.models import Membership, StudyGroup, User

DEMO_PASSWORD = "password123"

USERS = ["Alice", "Bob", "Carol", "Dave", "Erin"]

# (title, subject, description, capacity, organiser, {member: status})
GROUPS = [
    ("Calculus I exam prep", "Mathematics", "Weekly problem solving before the midterm.", 5,
     "Alice", {"Bob": "approved", "Carol": "pending"}),
    ("Linear algebra study circle", "Mathematics", "Matrices, vector spaces and eigenvalues.", 3,
     "Bob", {"Alice": "approved", "Dave": "approved", "Erin": "pending"}),  # full group
    ("Intro to Python", "Computer Science", "Practice exercises and small projects.", 4,
     "Carol", {"Dave": "pending", "Erin": "rejected"}),
    ("Organic chemistry lab review", "Chemistry", "Reaction mechanisms and lab report help.", 6,
     "Dave", {"Alice": "left", "Bob": "pending"}),
    ("World history reading group", "History", "One chapter a week, discussion on Fridays.", 4,
     "Erin", {"Carol": "approved"}),
    ("Mechanics problem sets", "Physics", "Newton's laws, energy and momentum.", 8,
     "Alice", {"Erin": "pending"}),
]
FULL_GROUP = "Linear algebra study circle"


def seed() -> None:
    hasher = PasswordHasher()
    with SessionLocal() as db:
        db.execute(text("TRUNCATE memberships, study_groups, users RESTART IDENTITY CASCADE"))
        users = {
            name: User(email=f"{name.lower()}@example.com", display_name=name, password_hash=hasher.hash(DEMO_PASSWORD))
            for name in USERS
        }
        db.add_all(users.values())
        db.flush()

        for title, subject, description, capacity, organiser, members in GROUPS:
            group = StudyGroup(title=title, subject=subject, description=description,
                               capacity=capacity, organiser_id=users[organiser].id)
            db.add(group)
            db.flush()
            db.add(Membership(group_id=group.id, user_id=users[organiser].id, status="approved"))
            db.add_all(Membership(group_id=group.id, user_id=users[name].id, status=status)
                       for name, status in members.items())
        db.commit()

        full = db.scalar(select(StudyGroup).where(StudyGroup.title == FULL_GROUP))
        approved = db.scalar(select(func.count()).where(Membership.group_id == full.id, Membership.status == "approved"))
        assert approved == full.capacity, "seed data must contain one full group"

    print("Cleared users, study_groups, memberships and inserted demo data:")
    print(f"  {len(USERS)} users, {len(GROUPS)} groups, full group: '{FULL_GROUP}' ({approved}/{full.capacity})")
    print(f"  Login with e.g. alice@example.com / {DEMO_PASSWORD} (demo-only password)")


if __name__ == "__main__":
    seed()
