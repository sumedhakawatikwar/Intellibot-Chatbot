import hashlib
import hmac
import re
import secrets

from backend.database_service import (
    get_connection,
    initialize_database
)


EMAIL_PATTERN = re.compile(
    r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$"
)

USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_]{3,32}$")


def _normalize_username(username: str) -> str:

    if not isinstance(username, str):
        raise ValueError(
            "Enter a valid email address."
        )

    clean = username.strip()

    if (
        not EMAIL_PATTERN.fullmatch(clean)
        and not USERNAME_PATTERN.fullmatch(clean)
    ):
        raise ValueError(
            "Enter a valid email address."
        )

    return clean.lower()


def _check_password(password: str) -> str:

    if not isinstance(password, str) or len(password) < 6:
        raise ValueError(
            "Password must be at least 6 characters."
        )

    if len(password) > 128:
        raise ValueError(
            "Password must be 128 characters or less."
        )

    return password


def _hash_password(password: str, salt: bytes) -> str:

    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        200_000
    )

    return digest.hex()


def _normalize_role(role: str) -> str:

    if role not in {"admin", "student"}:
        raise ValueError(
            "Choose Student or Admin sign-in."
        )

    return role


def register_user(
    username: str,
    password: str,
    role: str = "student"
) -> dict:

    clean_username = _normalize_username(username)
    clean_password = _check_password(password)
    clean_role = _normalize_role(role)

    initialize_database()

    salt = secrets.token_bytes(16)
    password_hash = _hash_password(clean_password, salt)

    with get_connection() as connection:

        existing = connection.execute(
            """
            SELECT id
            FROM users
            WHERE username = ?
            """,
            (clean_username,)
        ).fetchone()

        if existing is not None:
            raise ValueError(
                "That email is already registered."
            )

        connection.execute(
            """
            INSERT INTO users (
                username,
                password_hash,
                password_salt,
                role
            )
            VALUES (?, ?, ?, ?)
            """,
            (
                clean_username,
                password_hash,
                salt.hex(),
                clean_role
            )
        )

        connection.commit()

    return {
        "username": clean_username,
        "role": clean_role,
        "message": "Account created. Sign in to continue."
    }


def login_user(
    username: str,
    password: str,
    role: str = "student"
) -> dict:

    clean_username = _normalize_username(username)
    clean_password = _check_password(password)
    clean_role = _normalize_role(role)

    initialize_database()

    with get_connection() as connection:

        row = connection.execute(
            """
            SELECT
                id,
                username,
                password_hash,
                password_salt,
                role
            FROM users
            WHERE username = ?
            """,
            (clean_username,)
        ).fetchone()

    if row is None:
        raise PermissionError(
            "Email or password is incorrect."
        )

    salt = bytes.fromhex(row["password_salt"])
    expected = row["password_hash"]
    actual = _hash_password(clean_password, salt)

    if not hmac.compare_digest(expected, actual):
        raise PermissionError(
            "Email or password is incorrect."
        )

    account_role = row["role"] or "student"

    if account_role != clean_role:
        label = (
            "an admin"
            if account_role == "admin"
            else "a student"
        )
        raise PermissionError(
            f"This account is {label}. "
            f"Use the {account_role.title()} sign-in."
        )

    return create_session(
        row["id"],
        row["username"],
        account_role
    )


def create_session(
    user_id: int,
    username: str,
    role: str = "student"
) -> dict:

    token = secrets.token_urlsafe(32)

    initialize_database()

    with get_connection() as connection:

        connection.execute(
            """
            INSERT INTO sessions (token, user_id)
            VALUES (?, ?)
            """,
            (token, user_id)
        )

        connection.commit()

    return {
        "token": token,
        "username": username,
        "role": role
    }


def get_user_for_token(token: str) -> dict | None:

    if not token:
        return None

    initialize_database()

    with get_connection() as connection:

        row = connection.execute(
            """
            SELECT users.id, users.username, users.role
            FROM sessions
            JOIN users ON users.id = sessions.user_id
            WHERE sessions.token = ?
            """,
            (token,)
        ).fetchone()

    if row is None:
        return None

    return {
        "id": row["id"],
        "username": row["username"],
        "role": row["role"] or "student"
    }


def logout_token(token: str) -> None:

    if not token:
        return

    initialize_database()

    with get_connection() as connection:

        connection.execute(
            """
            DELETE FROM sessions
            WHERE token = ?
            """,
            (token,)
        )

        connection.commit()
