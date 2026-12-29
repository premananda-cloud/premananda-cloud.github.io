"""Entry point. The web interface arrives in phase 3."""

import argparse
import sys
from pathlib import Path

from src import build, db, export

ROOT = Path(__file__).resolve().parent.parent
DATABASE = ROOT / "data" / "portfolio.db"
EXPORT = ROOT / "data" / "portfolio.yaml"
OLD_YAML = ROOT / "assets" / "projects.yaml"


def main():
    parser = argparse.ArgumentParser(description="Portfolio manager")
    parser.add_argument(
        "command", choices=["import-old", "export", "restore", "build"],
        help="import-old: load assets/projects.yaml once; export: write "
             "data/portfolio.yaml; restore: rebuild an empty database from it; "
             "build: generate site/")
    command = parser.parse_args().command

    try:
        with db.session(DATABASE) as conn:
            if command == "import-old":
                count = export.import_old_yaml(conn, OLD_YAML)
                export.export_yaml(conn, EXPORT)
                print(f"Imported {count} projects and wrote {EXPORT}")
            elif command == "export":
                export.export_yaml(conn, EXPORT)
                print(f"Wrote {EXPORT}")
            elif command == "build":
                print(f"Built {build.build_site(conn, ROOT)}")
            else:
                export.import_yaml(conn, EXPORT)
                print(f"Restored the database from {EXPORT}")
    except (RuntimeError, ValueError, OSError) as error:
        sys.exit(f"Error: {error}")


if __name__ == "__main__":
    main()
