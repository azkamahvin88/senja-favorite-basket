"""Sandbox entrypoint: copy PREDICTED.json to /output/PREDICTED.json."""
import os
import shutil
import sys


def main() -> int:
    for src in ("/bot/PREDICTED.json", "PREDICTED.json"):
        if os.path.isfile(src):
            os.makedirs("/output", exist_ok=True)
            shutil.copyfile(src, "/output/PREDICTED.json")
            return 0
    print("PREDICTED.json missing: bind step has not run yet", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
