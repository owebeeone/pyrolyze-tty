"""Build with a PAX-aware frontend and verify every tar header before staging."""

import argparse
import shutil
import subprocess
import tarfile
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]


class PosixHeader(tarfile.TarInfo):
    @classmethod
    def frombuf(cls, buf, encoding, errors):
        # tarfile normally hides extended headers when yielding members.
        member = super().frombuf(buf, encoding, errors)
        if buf[257:265] != tarfile.POSIX_MAGIC:
            raise ValueError(f"Non-POSIX tar header for {member.name!r}")
        return member


def check_sdist(path):
    with tarfile.open(path, "r:gz", tarinfo=PosixHeader) as archive:
        if not archive.getmembers():
            raise ValueError("Empty source distribution")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=ROOT / "dist")
    parser.add_argument("--check", type=Path, help="Validate an existing source archive and exit")
    args = parser.parse_args()
    if args.check:
        check_sdist(args.check)
        return
    output = args.out_dir
    with TemporaryDirectory() as tmp:
        subprocess.run(
            ["uvx", "--from", "uv==0.14.0", "uv", "build", "--out-dir", tmp],
            cwd=ROOT,
            check=True,
        )
        (source,) = Path(tmp).glob("*.tar.gz")
        (wheel,) = Path(tmp).glob("*.whl")
        check_sdist(source)
        output.mkdir(parents=True, exist_ok=True)
        for artifact in (source, wheel):
            print(shutil.copy2(artifact, output))


if __name__ == "__main__":
    main()
