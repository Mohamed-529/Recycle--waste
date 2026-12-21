"""Combined Phase 8 gate against an isolated real API, model and database."""

import argparse
import json
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener
from uuid import uuid4

from PIL import Image, ImageEnhance
from pymongo import MongoClient

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "frontend"
ROLES = ("reporter", "dispatcher", "collector", "recycler", "verifier")


def wait_for(url: str, process: subprocess.Popen, timeout: int = 30) -> None:
    opener = build_opener(ProxyHandler({}))
    deadline = time.monotonic() + timeout
    while process.poll() is None and time.monotonic() < deadline:
        try:
            with opener.open(url, timeout=1) as response:
                if response.status == 200:
                    return
        except (URLError, TimeoutError):
            time.sleep(0.25)
    raise RuntimeError(f"Service did not become ready at {url}")


def stop(process: subprocess.Popen) -> None:
    if process.poll() is None:
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True, check=False)
        else:
            process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def browser(npm: str, argv: argparse.Namespace) -> None:
    uri = os.environ["WASTE_TEST_MONGO_URI"]
    photo = Path(os.environ["WASTE_VISION_TEST_IMAGE"]).resolve(strict=True)
    database = f"waste_ui_{uuid4().hex[:16]}"
    with MongoClient(uri, serverSelectionTimeoutMS=5000) as client, ExitStack() as stack:
        if not client.admin.command("hello").get("setName"):
            raise RuntimeError("A real MongoDB replica set is required")
        stack.callback(client.drop_database, database)
        tmp = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix="waste-ui-")))
        env = os.environ.copy()
        entries = []
        for role in ROLES:
            token = secrets.token_urlsafe(40)
            env[f"WASTE_BROWSER_{role.upper()}"] = token
            entries.append({"id": role, "tenant": "browser-test", "role": role,
                            "token_sha256": sha256(token.encode()).hexdigest()})
        credentials = tmp / "actors.json"
        credentials.write_text(json.dumps(entries), encoding="utf-8")
        if os.name != "nt":
            credentials.chmod(0o600)
        after = tmp / "after.jpg"
        with Image.open(photo) as source:
            ImageEnhance.Brightness(source.convert("RGB")).enhance(0.66).save(after)
        env.update(
            WASTE_CREDENTIALS_PATH=str(credentials), WASTE_MONGO_URI=uri, WASTE_MONGO_DATABASE=database,
            WASTE_BROWSER_PHOTO=str(photo), WASTE_BROWSER_AFTER=str(after),
            WASTE_BROWSER_URL=f"http://127.0.0.1:{argv.web_port}",
            WASTE_API_URL=f"http://127.0.0.1:{argv.api_port}",
        )
        logs = [tmp / "backend.log", tmp / "frontend.log"]
        commands = [
            ([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1",
              "--port", str(argv.api_port), "--no-access-log"], ROOT / "backend"),
            (["node", str(WEB / "node_modules/vite/bin/vite.js"), "preview", "--host", "127.0.0.1",
              "--port", str(argv.web_port), "--strictPort"], WEB),
        ]
        try:
            for (command, folder), log, url in zip(
                commands, logs, (env["WASTE_API_URL"] + "/healthz", env["WASTE_BROWSER_URL"]), strict=True
            ):
                output = stack.enter_context(log.open("w", encoding="utf-8"))
                service = subprocess.Popen(command, cwd=folder, env=env, stdout=output, stderr=subprocess.STDOUT)
                stack.callback(stop, service)
                wait_for(url, service)
            subprocess.run([npm, "run", "e2e"], cwd=WEB, env=env, check=True)
        except (RuntimeError, subprocess.CalledProcessError):
            for log in logs:
                if log.exists():
                    print(log.name, log.read_text(encoding="utf-8", errors="replace")[-2500:].encode("ascii", "replace").decode())
            raise


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--api-port", type=int, default=8190)
    parser.add_argument("--web-port", type=int, default=4190)
    parser.add_argument("--lane", choices=("all", "static", "browser"), default="all")
    argv = parser.parse_args()
    npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
    if not npm:
        raise RuntimeError("npm is required")
    if argv.lane != "browser":
        for args in (("run", "lint"), ("run", "build"), ("run", "test"), ("audit", "--audit-level=moderate")):
            subprocess.run([npm, *args], cwd=WEB, check=True)
    if argv.lane != "static":
        if argv.lane == "all":
            subprocess.run([sys.executable, "scripts/quality_gate.py", "--integration"], cwd=ROOT, check=True)
        browser(npm, argv)


if __name__ == "__main__":
    main()
