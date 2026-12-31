"""The archive an institution unpacks (self-hosting part 7, I1): `compose.yaml` with our two images
as they are given, the settings to copy, the lessons, and a page of help. Standard library only.

    python3 ops/site/pack.py --api IMAGE --web IMAGE --content FILE OUT"""

import argparse
import io
import tarfile
from pathlib import Path

HERE = Path(__file__).parent
FOLDER = "comeni-code-site"


def compose(api: str, web: str) -> str:
    text = (HERE / "compose.yaml").read_text(encoding="utf-8")
    for name, image in (("comeni-code-api", api), ("comeni-code-web", web)):
        line = f"image: {name}\n"
        if text.count(line) != 1:
            raise ValueError(f"compose.yaml must name {name} once")
        text = text.replace(line, f"image: {image}\n")
    return text


def pack(api: str, web: str, content: bytes) -> bytes:
    files = {
        "compose.yaml": compose(api, web).encode(),
        "env.example": (HERE / "env.example").read_bytes(),
        "README.md": (HERE / "README.md").read_bytes(),
        "site": (HERE / "site").read_bytes(),
        "content.tar.gz": content,
    }
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w:gz") as archive:
        for name in ("", "/tls", "/backups"):
            folder = tarfile.TarInfo(f"{FOLDER}{name}")
            folder.type, folder.mode = tarfile.DIRTYPE, 0o755
            archive.addfile(folder)
        for name, data in files.items():
            entry = tarfile.TarInfo(f"{FOLDER}/{name}")
            entry.size, entry.mode = len(data), 0o755 if name == "site" else 0o644
            archive.addfile(entry, io.BytesIO(data))
    return out.getvalue()


def main() -> None:
    asked = argparse.ArgumentParser(description="Make the archive an institution unpacks.")
    asked.add_argument("--api", required=True, help="our API image, by fingerprint")
    asked.add_argument("--web", required=True, help="our web image, by fingerprint")
    asked.add_argument("--content", required=True, type=Path, help="a published content package")
    asked.add_argument("out", type=Path)
    args = asked.parse_args()
    args.out.write_bytes(pack(args.api, args.web, args.content.read_bytes()))


if __name__ == "__main__":
    main()
