"""Generate the four DEMO1 Signapse clips once and save them by cache key.

Run with environment variables SIGNAPSE_CLIENT_ID and SIGNAPSE_CLIENT_SECRET.
No credential is accepted on the command line or written to disk.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FUNCTION_ROOT = ROOT / "studio" / "functions" / "generate_stop"
sys.path.insert(0, str(FUNCTION_ROOT))

from app.main import cache_key  # noqa: E402
from app import signapse  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="List planned clips without calling Signapse.")
    args = parser.parse_args()
    demo = json.loads((ROOT / "docs" / "demo" / "demo-tour.json").read_text(encoding="utf-8"))
    output = ROOT / "cloud" / "media"
    output.mkdir(parents=True, exist_ok=True)
    language = demo.get("signLanguage", "asl")
    for stop in demo["stops"]:
        text = stop["text"]
        digest = cache_key("sign", language, "sign:signapse", text)
        target = output / f"{digest}.mp4"
        if target.exists():
            print(f"skip {stop['position']}: {target.name}")
            continue
        if args.dry_run:
            print(f"would generate {stop['position']}: {target.name}")
            continue
        result = signapse.generate(text)
        content = result.file_bytes if result.file_bytes else signapse.download(result.url)
        target.write_bytes(content)
        print(f"saved {stop['position']}: {target.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
