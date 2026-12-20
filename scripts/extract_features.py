"""Extract all six CBVR feature groups from one query video."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from cbvr.features.combined import extract_all_from_path, extract_query_from_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path, help="Input MP4 video")
    parser.add_argument("--output", type=Path, help="Optional JSON output path")
    parser.add_argument("--strict-catalog", action="store_true",
                        help="Use the strict 25 FPS catalog reader instead of query adaptation")
    arguments = parser.parse_args()
    extract = extract_all_from_path if arguments.strict_catalog else extract_query_from_path
    record = {
        "path": arguments.video.as_posix(),
        **extract(arguments.video).to_dict(),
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
