"""Generate a demo tour's Signapse clips once and save them by cache key.

DEMO1 (docs/demo/demo-tour.json) by default; --tour names another demo file,
such as docs/demo/gorilla-trek.json for GOR1.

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
    parser.add_argument("--only", type=int, metavar="N", help="Generate only the stop at position N.")
    parser.add_argument("--tour", type=Path, default=ROOT / "docs" / "demo" / "demo-tour.json",
                        help="The demo tour file (default docs/demo/demo-tour.json).")
    args = parser.parse_args()
    tour = args.tour if args.tour.is_absolute() else Path.cwd() / args.tour
    demo = json.loads(tour.read_text(encoding="utf-8"))
    output = ROOT / "cloud" / "media"
    output.mkdir(parents=True, exist_ok=True)
    # As Setup and the Function: trimmed, lower case, "asl" when blank.
    language = str(demo.get("signLanguage") or "").strip().lower() or "asl"
    stops = demo["stops"]
    if args.only is not None:
        stops = [stop for stop in stops if stop["position"] == args.only]
        if not stops:
            positions = ", ".join(str(stop["position"]) for stop in demo["stops"])
            parser.error(f"--only {args.only}: no stop at that position (positions: {positions})")
    for stop in stops:
        text = stop.get("signText") or stop["text"]   # sign_text wins, as in the Function
        digest = cache_key("sign", language, "sign:signapse", text)
        target = output / f"{digest}.mp4"
        if target.exists():
            print(f"skip {stop['position']}: {target.name}")
            continue
        if args.dry_run:
            print(f"would generate {stop['position']}: {target.name}")
            continue
        try:
            result = signapse.generate(text)
            content = result.file_bytes if result.file_bytes else signapse.download(result.url)
        except signapse.SignapseDownloadError as error:
            # Generated, maybe paid for, but not fetched: never generate it again here.
            print(f"stop {stop['position']}: generated but not downloaded. {error}", file=sys.stderr)
            return 1
        except signapse.SignapseError as error:
            print(f"stop {stop['position']}: {error}", file=sys.stderr)
            return 2 if " 402" not in str(error) else 402
        target.write_bytes(content)
        print(f"saved {stop['position']}: {target.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
