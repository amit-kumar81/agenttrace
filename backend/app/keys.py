"""Creates project keys and looks up which project a key belongs to."""

import hashlib
import secrets


def hash_key(key):
    """Turn a key into a fingerprint that can't be turned back into the key.

    We store only this, so someone who reads the database still has no usable
    keys. Passwords need a slow hash such as bcrypt because people pick easy
    ones. These keys are long and random, so guessing is hopeless and a fast
    hash is fine.
    """
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def create_project(db, name):
    """Add a project and return its key. This is the only time the key is visible."""
    key = "at_" + secrets.token_urlsafe(32)
    db.execute(
        # %s keeps values apart from the SQL, which prevents SQL injection.
        "INSERT INTO projects (name, key_hash) VALUES (%s, %s)",
        (name, hash_key(key)),
    )
    return key


def find_project(db, key):
    return db.execute(
        "SELECT id, name FROM projects WHERE key_hash = %s", (hash_key(key),)
    ).fetchone()
