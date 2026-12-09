"""Obsługuje konta użytkowników i bezpieczne sprawdzanie haseł."""
import hashlib
import hmac
import os

from core.errors import BusinessError, ValidationError
from core.validation import validate_record
from core.schemas import USER_FIELDS

ITERATIONS = 200_000


def hash_password(password):
    """Zapisuje hasło w postaci bezpiecznego skrótu z losową solą."""
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, ITERATIONS)
    return f"pbkdf2_sha256${ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password, stored):
    """Sprawdza, czy podane hasło pasuje do zapisanego skrótu."""
    try:
        scheme, iterations, salt_hex, hash_hex = stored.split("$")
        if scheme != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"),
                                     bytes.fromhex(salt_hex), int(iterations))
        return hmac.compare_digest(digest.hex(), hash_hex)
    except (ValueError, AttributeError):
        return False


class User:
    """Przechowuje podstawowe informacje o zalogowanym użytkowniku."""

    def __init__(self, user_id, username, role):
        self.id = user_id
        self.username = username
        self.role = role

    @property
    def is_admin(self):
        return self.role == "admin"


class AuthService:
    """Zakłada konta i sprawdza dane logowania użytkowników."""

    def __init__(self, db):
        self.db = db

    def register(self, username, password, password2=None, role="operator"):
        """Sprawdza formularz rejestracji i zapisuje nowe konto."""
        data = validate_record(USER_FIELDS, {"username": username, "password": password,
                                             "password2": password if password2 is None else password2})
        if data["password"] != data["password2"]:
            raise ValidationError("Hasła nie są identyczne.", {"password2": "Hasła nie są identyczne."})
        if self.db.query_one("SELECT id FROM Users WHERE username = ?", (data["username"],)):
            raise ValidationError("Taka nazwa użytkownika już istnieje.",
                                  {"username": "Taka nazwa użytkownika już istnieje."})
        cur = self.db.execute("INSERT INTO Users(username, password_hash, role) VALUES (?, ?, ?)",
                              (data["username"], hash_password(data["password"]), role))
        self.db.audit("Dodano", "Użytkownik", data["username"], username=data["username"])
        return cur.lastrowid

    def authenticate(self, username, password):
        """Loguje użytkownika albo zgłasza czytelny błąd logowania."""
        row = self.db.query_one("SELECT * FROM Users WHERE username = ?", ((username or "").strip(),))
        if not row or not verify_password(password or "", row["password_hash"]):
            raise BusinessError("Nieprawidłowa nazwa użytkownika lub hasło.")
        self.db.audit("Logowanie", "Użytkownik", row["username"], username=row["username"])
        return User(row["id"], row["username"], row["role"])
