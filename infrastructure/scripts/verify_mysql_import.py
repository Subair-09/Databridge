"""Verify a DataBridge export ZIP by importing its SQL files in order into a real MySQL server.

Usage:
    python infrastructure/scripts/verify_mysql_import.py --zip path/to/export.zip \
        --host 127.0.0.1 --user root --password testrootpassword --database databridge_import_test
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description="Import a DataBridge ZIP into MySQL and verify integrity.")
    parser.add_argument("--zip", required=True, help="Path to DataBridge export ZIP")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", default="3306")
    parser.add_argument("--user", default="root")
    parser.add_argument("--password", required=True)
    parser.add_argument("--database", default="databridge_import_test")
    args = parser.parse_args()

    zip_path = Path(args.zip)
    if not zip_path.exists():
        print(f"ZIP file not found: {zip_path}", file=sys.stderr)
        return 1

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        with zipfile.ZipFile(zip_path, "r") as zf:
            bad = zf.testzip()
            if bad is not None:
                print(f"ZIP CRC error in {bad}", file=sys.stderr)
                return 1
            zf.extractall(tmp_dir)

        ordered_sql: list[Path] = []
        if (tmp_dir / "schema.sql").exists():
            ordered_sql.append(tmp_dir / "schema.sql")
        if (tmp_dir / "data.sql").exists():
            ordered_sql.append(tmp_dir / "data.sql")
        else:
            ordered_sql.extend(sorted(tmp_dir.glob("data_*.sql")))
        if (tmp_dir / "relationships.sql").exists():
            ordered_sql.append(tmp_dir / "relationships.sql")

        for sql_file in ordered_sql:
            print(f"Importing {sql_file.name} into MySQL {args.database}...")
            cmd = [
                "mysql",
                f"--host={args.host}",
                f"--port={args.port}",
                f"--user={args.user}",
                f"--password={args.password}",
                "--default-character-set=utf8mb4",
                args.database,
            ]
            with sql_file.open("rb") as fh:
                res = subprocess.run(cmd, stdin=fh, capture_output=True)
            if res.returncode != 0:
                print(f"FAILED importing {sql_file.name}: {res.stderr.decode('utf-8', 'replace')}", file=sys.stderr)
                return res.returncode

        report_path = tmp_dir / "migration-report.json"
        if report_path.exists():
            report = json.loads(report_path.read_text(encoding="utf-8"))
            print(f"Import succeeded! Expected tables: {report.get('generated_tables')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
