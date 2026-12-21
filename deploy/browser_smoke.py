"""Verify the deployed TLS origin, then drive the real five-role browser suite."""

import argparse
import json
import os
import shutil
import ssl
import subprocess
import tempfile
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPSHandler, ProxyHandler, Request, build_opener

from PIL import Image, ImageEnhance

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("runtime", type=Path)
    parser.add_argument("image", type=Path)
    parser.add_argument("--url", default="https://localhost:8443")
    args = parser.parse_args()
    origin = args.url.rstrip("/")
    url = urlsplit(origin)
    if url.scheme != "https" or url.path or url.username or url.password or url.query or url.fragment:
        parser.error("Use an HTTPS origin")
    ca = args.runtime / "tls.crt"
    loopback = url.hostname == "localhost"
    trust = ssl.create_default_context(cafile=str(ca)) if loopback else ssl.create_default_context()
    opener = build_opener(ProxyHandler({}), HTTPSHandler(context=trust))
    with opener.open(origin + "/readyz", timeout=10) as result:
        if json.load(result) != {"status": "ready"}:
            raise RuntimeError("Deployment is not ready")
        if "frame-ancestors 'none'" not in result.headers.get("Content-Security-Policy", ""):
            raise RuntimeError("Deployment CSP is missing")
    try:
        opener.open(Request(origin + "/api/session", headers={"Origin": "https://untrusted.invalid"}), timeout=10)
        raise RuntimeError("Unexpected cross-origin response")
    except HTTPError as error:
        if error.code != 403:
            raise
    npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
    if not npm:
        raise RuntimeError("npm is required")
    tokens = json.loads((args.runtime / "actor-access.json").read_text(encoding="utf-8"))
    photo = args.image.resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix="loopline-release-browser-") as directory:
        after = Path(directory) / "after.jpg"
        with Image.open(photo) as source:
            ImageEnhance.Brightness(source.convert("RGB")).enhance(0.66).save(after)
        env = {
            **os.environ, "WASTE_BROWSER_URL": origin, "WASTE_BROWSER_PHOTO": str(photo),
            "WASTE_BROWSER_AFTER": str(after), "WASTE_TEST_LOCAL_CERTIFICATE": "1" if loopback else "0",
            **{f"WASTE_BROWSER_{role.upper()}": token for role, token in tokens.items()},
        }
        subprocess.run([npm, "run", "e2e"], cwd=ROOT / "frontend", env=env, check=True)


if __name__ == "__main__":
    main()
