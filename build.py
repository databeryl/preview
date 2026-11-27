"""CLI entry: build | messages --lang | verify | suppress <sr_no> | prune --days N"""
import sys

from sitegen.cli import main

if __name__ == "__main__":
    sys.exit(main())
