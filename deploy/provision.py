"""Create private runtime files for an isolated ReclaimLoop deployment."""

import argparse
import json
import os
import re
import secrets
import shutil
import subprocess
from hashlib import file_digest, sha256
from pathlib import Path
from urllib.parse import quote

ROLES = ("reporter", "dispatcher", "collector", "recycler", "verifier")


def write(destination: Path, value: str, *, mounted: bool = True) -> None:
    destination.write_text(value, encoding="utf-8")
    if os.name != "nt":
        destination.chmod(0o644 if mounted else 0o600)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("model", type=Path)
    parser.add_argument("--digest", required=True)
    parser.add_argument("--version", default="camthink-litter-yolov8-file-621")
    parser.add_argument("--labels", nargs="+", default=["litter"])
    parser.add_argument("--tenant", default="loopline")
    parser.add_argument("--port", type=int, default=8443)
    parser.add_argument("--tag", default="local")
    parser.add_argument("--revision", default="local")
    parser.add_argument("--openssl", default="openssl")
    parser.add_argument("--tls-cert", type=Path)
    parser.add_argument("--tls-key", type=Path)
    args = parser.parse_args()
    model = args.model.resolve(strict=True)
    with model.open("rb") as source:
        if file_digest(source, "sha256").hexdigest() != args.digest.lower():
            parser.error("Model SHA-256 does not match")
    if not 1024 <= args.port <= 65535:
        parser.error("HTTPS port must be between 1024 and 65535")
    if bool(args.tls_cert) != bool(args.tls_key):
        parser.error("Provide both TLS files or neither for a local certificate")
    fields = (args.tenant, args.tag, args.revision, args.version, *args.labels)
    if any(not re.fullmatch(r"[a-zA-Z0-9_.-]{1,100}", value) for value in fields):
        parser.error("Tenant, tag, revision, version and labels must be simple identifiers")
    target = args.directory.resolve()
    target.mkdir(mode=0o700, parents=True)
    if os.name != "nt":
        target.chmod(0o700)
    write(target / "mongo-admin", secrets.token_urlsafe(36))
    app_password = secrets.token_urlsafe(36)
    write(target / "mongo-app", app_password)
    write(target / "mongo-key", secrets.token_hex(96))
    write(target / "mongo-uri",
          "mongodb://loopline_api:" + quote(app_password, safe="") + "@mongo:27017/loopline?replicaSet=loopline")
    tokens = {role: secrets.token_urlsafe(36) for role in ROLES}
    write(target / "actor-access.json", json.dumps(tokens, indent=2), mounted=False)
    write(target / "actors.json", json.dumps([
        {"id": role, "tenant": args.tenant, "role": role, "token_sha256": sha256(token.encode()).hexdigest()}
        for role, token in tokens.items()
    ]))
    for name in ("policies.json", "factors.json"):
        write(target / name, "[]\n")
    crt, key = target / "tls.crt", target / "tls.key"
    if args.tls_cert and args.tls_key:
        shutil.copyfile(args.tls_cert, crt)
        shutil.copyfile(args.tls_key, key)
    else:
        subprocess.run([args.openssl, "req", "-x509", "-newkey", "rsa:2048", "-sha256", "-days", "14",
                        "-nodes", "-subj", "/CN=localhost", "-addext", "subjectAltName=DNS:localhost,IP:127.0.0.1",
                        "-keyout", str(key), "-out", str(crt)], check=True, capture_output=True)
    if os.name != "nt":
        crt.chmod(0o644)
        key.chmod(0o644)
    variables = {
        "WASTE_RELEASE_DIR": target.as_posix(), "WASTE_MODEL_PATH": model.as_posix(),
        "WASTE_MODEL_DIGEST": args.digest.lower(), "WASTE_MODEL_VERSION": args.version,
        "WASTE_MODEL_LABELS": json.dumps(args.labels), "WASTE_MODEL_THRESHOLD": "0.10", "WASTE_HTTPS_PORT": args.port,
        "WASTE_IMAGE_TAG": args.tag, "WASTE_RELEASE_REVISION": args.revision, "WASTE_BIND_ADDRESS": "127.0.0.1",
    }
    if any("'" in str(value) or "\n" in str(value) for value in variables.values()):
        parser.error("Runtime values cannot contain line breaks or single quotes")
    write(target / "release.env", "\n".join(f"{key}='{value}'" for key, value in variables.items()) + "\n", mounted=False)
    print("Private runtime files created. Read actor-access.json locally to obtain scoped tokens.")


if __name__ == "__main__":
    main()
