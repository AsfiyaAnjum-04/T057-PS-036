from __future__ import annotations

import argparse
from pathlib import Path

from .data_loader import load_flights
from .lifecycle import Engine


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Process airline booking commands and write CSV reports.")
    parser.add_argument("--flights", type=Path, default=Path("data/sample/flights.csv"), help="flight input CSV")
    parser.add_argument("--fare-buckets", type=Path, default=Path("data/sample/fare_buckets.csv"), help="fare bucket input CSV")
    parser.add_argument("--commands", type=Path, default=Path("data/sample/commands.txt"), help="pipe-delimited commands file")
    parser.add_argument("--output-dir", type=Path, default=Path("output"), help="directory for generated CSV files")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        flights = load_flights(args.flights, args.fare_buckets)
        engine = Engine(flights)
        engine.process_file(args.commands)
        engine.write_reports(args.output_dir)
    except (OSError, ValueError) as exc:
        print(f"airline-engine: error: {exc}")
        return 2
    print(f"Processed {args.commands}; reports written to {args.output_dir.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

