"""Extract all six CBVR feature groups from one query video."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from cbvr.features.combined import extract_all_from_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path, help="Input MP4 video")
    parser.add_argument("--output", type=Path, help="Optional JSON output path")
    arguments = parser.parse_args()
    record = {
        "path": arguments.video.as_posix(),
        **extract_all_from_path(arguments.video).to_dict(),
    }
    payload = json.dumps(record, ensure_ascii=False, indent=2) + "\n"
    if arguments.output is None:
        print(payload, end="")
    else:
        arguments.output.parent.mkdir(parents=True, exist_ok=True)
        arguments.output.write_text(payload, encoding="utf-8")
        print(arguments.output.resolve())


if __name__ == "__main__":
    main()
