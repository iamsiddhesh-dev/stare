"""Create .env (if missing), give it a HydraDB token, and write the token file compose mounts."""

import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = ROOT / ".env"
TOKEN_FILE = ROOT / ".hydradb" / "auth-token"


def main() -> None:
    source = ENV_FILE if ENV_FILE.exists() else ROOT / ".env.example"
    lines = source.read_text(encoding="utf-8-sig").splitlines()

    token = ""
    for line in lines:
        key, _, value = line.partition("=")
        if key.strip() == "HYDRADB_TOKEN":
            token = value.strip().strip("\"'")

    if not token:
        token = secrets.token_hex(24)
        lines = [line for line in lines if line.partition("=")[0].strip() != "HYDRADB_TOKEN"]
        lines.append(f"HYDRADB_TOKEN={token}")
        ENV_FILE.write_bytes(("\n".join(lines) + "\n").encode())
        print("wrote a new HYDRADB_TOKEN to .env")

    TOKEN_FILE.parent.mkdir(exist_ok=True)
    TOKEN_FILE.write_bytes(f"{token}\n".encode())


if __name__ == "__main__":
    main()
