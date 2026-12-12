"""Copy Teta's four gorilla-trek drawings into cloud/media for GOR1.

visit/public/mock-media/picture-sN.svg  ->  cloud/media/gor1-picture-sN.svg

The cloud serves them at /media/gor1-picture-sN.svg, the URLs Setup's
"Make GOR1 stops ready" writes as each stop's picture media
(docs/demo/gorilla-trek.json). cloud/media is not committed, so run this
once on each computer that runs the cloud:

    python scripts/gor1_pictures.py

Only the drawings are copied. The sign-sN.mp4 files beside them are
placeholders and are never published as sign media.
"""
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "visit" / "public" / "mock-media"
TARGET = ROOT / "cloud" / "media"


def main() -> None:
    TARGET.mkdir(parents=True, exist_ok=True)
    for n in range(1, 5):
        source = SOURCE / f"picture-s{n}.svg"
        target = TARGET / f"gor1-picture-s{n}.svg"
        shutil.copyfile(source, target)
        print(f"{target.relative_to(ROOT)}  {target.stat().st_size} bytes")


if __name__ == "__main__":
    main()
