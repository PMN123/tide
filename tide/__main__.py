"""Build a portable Tide report with python3 -m tide."""

from argparse import ArgumentParser
from pathlib import Path

from .report import build


def main():
    parser = ArgumentParser(description="Explore reporting bias with three synthetic scenarios.")
    parser.add_argument("--seed", type=int, default=710, help="unsigned 32-bit integer (default 710)")
    parser.add_argument("--out", type=Path, default=Path("report.html"),
                        help="new HTML file to create (default report.html)")
    args = parser.parse_args()
    if args.out.suffix.lower() != ".html":
        parser.error("choose an output file ending in .html")
    try:
        html = build(args.seed)
        with args.out.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(html)
    except FileExistsError:
        parser.error("output already exists, choose a new --out path")
    except (ValueError, OSError) as error:
        parser.error(str(error))
    print(f"Open {args.out} in your browser (seed {args.seed}).")


if __name__ == "__main__":
    main()
