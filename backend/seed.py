"""Create the two demo users (analyst, approver) and the list of companies.
Run from repo root: python -m backend.seed
Safe to run many times (idempotent)."""
import os

from dotenv import load_dotenv

from backend.db import get_connection
from backend.reference import COMPANIES
from backend.security import hash_password

load_dotenv()

# (username, .env key holding the password, role)
USERS = [
    ("analyst", "SEED_ANALYST_PASSWORD", "analyst"),
    ("approver", "SEED_APPROVER_PASSWORD", "approver"),
]


def main():
    with get_connection() as conn:
        with conn.cursor() as cur:
            for username, env_key, role in USERS:
                password = os.getenv(env_key)
                if not password:
                    raise SystemExit(f"Missing {env_key} in .env")
                cur.execute(
                    """
                    INSERT INTO users (username, password_hash, role)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (username) DO UPDATE
                    SET password_hash = EXCLUDED.password_hash,
                        role = EXCLUDED.role
                    """,
                    (username, hash_password(password), role),
                )
                print(f"Seeded user: {username} ({role})")
            for ticker, (cik, name, _) in COMPANIES.items():
                cur.execute(
                    "INSERT INTO companies (cik, ticker, name) VALUES (%s, %s, %s) ON CONFLICT DO NOTHING",
                    (cik, ticker, name),
                )
            print(f"Seeded {len(COMPANIES)} companies")
    print("Done.")


if __name__ == "__main__":
    main()
