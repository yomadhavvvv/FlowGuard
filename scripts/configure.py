"""Create local configuration without overwriting an existing .env."""

import os
from pathlib import Path
import secrets

if __name__ == "__main__":
    path = Path(".env")
    if not path.exists():
        with os.fdopen(
            os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w"
        ) as f:
            f.write("POSTGRES_PASSWORD=" + secrets.token_hex(24) + "\n")
        print("Created .env")
    else:
        print("Using existing .env")
