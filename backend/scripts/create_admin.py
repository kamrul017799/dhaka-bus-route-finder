"""Create an admin account, or make an existing user an admin.

Run from the backend folder, with the venv active:
    python -m scripts.create_admin admin@example.com "Admin Name" "a-strong-password"
"""
import sys

import src.models  # noqa: F401
from src.auth.service import get_user_by_email
from src.core.database import SessionLocal
from src.core.security import hash_password
from src.users.models import User


def main() -> None:
    if len(sys.argv) != 4:
        sys.exit('Usage: python -m scripts.create_admin EMAIL "NAME" "PASSWORD"')
    email, name, password = sys.argv[1].lower(), sys.argv[2], sys.argv[3]
    if len(password) < 8:
        sys.exit("Password must be at least 8 characters")

    db = SessionLocal()
    try:
        user = get_user_by_email(db, email)
        if user is None:
            db.add(User(name=name, email=email, hashed_password=hash_password(password), role="admin"))
            print(f"Admin created: {email}")
        else:
            user.role = "admin"
            print(f"Existing user is now an admin: {email}")
        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    main()