"""Create local Compose settings without overwriting an existing .env."""

import base64
from pathlib import Path
import platform
import secrets
import uuid


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    target = root / ".env"
    if target.exists():
        raise SystemExit(".env already exists; keeping your settings unchanged.")

    content = (root / ".env.example").read_text(encoding="utf-8")
    cluster_id = base64.urlsafe_b64encode(uuid.uuid4().bytes).decode().rstrip("=")
    content = content.replace("change-this-local-password", secrets.token_hex(24))
    content = content.replace("MkU3OEVBNTcwNTJENDM2Qk", cluster_id)
    content = content.replace("generate-airflow-key", secrets.token_hex(32))
    content = content.replace("generate-clickhouse-password", secrets.token_hex(24))
    if platform.machine().lower() not in {"arm64", "aarch64"}:
        content = content.replace("7.9.11.arm64", "7.9.11")

    # Exclusive creation protects settings even if another process creates .env.
    with target.open("x", encoding="utf-8") as output:
        target.chmod(0o600)
        output.write(content)
    print("Created .env with a local password and Kafka cluster ID.")


if __name__ == "__main__":
    main()
