"""Fetch and SHA-256 verify the configured ONNX artifact during cloud builds."""

import os
import re
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

DEFAULT_URL = "https://model.camthink.ai/api/v1/models/litter-detection-yolov8/file?file_id=621"
MAX_BYTES = 256 * 1024 * 1024


def main() -> None:
    target = Path(os.environ.get("WASTE_VISION_PATH", ".runtime/litter.onnx"))
    expected = os.environ["WASTE_VISION_DIGEST"].strip().lower()
    if not re.fullmatch(r"[0-9a-f]{64}", expected):
        raise SystemExit("WASTE_VISION_DIGEST must be a 64-character hex SHA-256")
    if target.is_file() and sha256(target.read_bytes()).hexdigest() == expected:
        print(f"Verified cached ONNX artifact at {target}")
        return
    url = os.environ.get("WASTE_MODEL_URL", DEFAULT_URL).strip()
    parsed = urlsplit(url)
    if parsed.scheme != "https" or not parsed.netloc:
        raise SystemExit("WASTE_MODEL_URL must use https://")
    request = Request(url, headers={"User-Agent": "ReclaimLoop-ModelFetch/0.1"})
    # Scheme is strictly validated as https:// above.
    with urlopen(request, timeout=60) as response:  # nosec B310
        payload = response.read(MAX_BYTES + 1)
    if len(payload) > MAX_BYTES:
        raise SystemExit("Model exceeds 256 MiB limit")
    actual = sha256(payload).hexdigest()
    if actual != expected:
        raise SystemExit(f"Model SHA-256 mismatch: expected {expected}, got {actual}")
    target.parent.mkdir(parents=True, exist_ok=True)
    staging = target.with_suffix(".onnx.tmp")
    staging.write_bytes(payload)
    staging.replace(target)
    print(f"Fetched and verified ONNX artifact ({len(payload)} bytes) -> {target}")


if __name__ == "__main__":
    main()
