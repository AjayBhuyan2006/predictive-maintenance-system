from sqlalchemy import select

from ..models import User
from ..security import hash_password


def get_by_email(session, email):
    return session.scalar(select(User).where(User.email == email.strip().lower()))


def add(session, name, email, password, role):
    user = User(name=name.strip(), email=email.strip().lower(), password_hash=hash_password(password), role=role)
    session.add(user)
    return user
