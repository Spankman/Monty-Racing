"""Verify and restore owner-private Monty research snapshots."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
from zipfile import ZipFile

DB_ZIP = "Monty-exchange-research-database.zip"
DB_MEMBER = "monty-exchange-private.sqlite"
PE = "au-racing-closing-lines-2026-09.csv.gz"
RAW_BUNDLES = ("Betfair-ANZ-Thoroughbreds-2020-2022.zip",
               "Betfair-ANZ-Thoroughbreds-2023-2025.zip",
               "Betfair-ANZ-Thoroughbreds-2026-publisher-files.zip")
SEPT = "ANZ_Thoroughbreds_2026_09.csv"
DB_DIGEST = "88c0a1781dd087ba7df027b281a245ddce7d698d20519af63b77a64728bfbff7"
PE_DIGEST = "c07364381341bf7d1f1c6f29fd40fd0b984d87d95507b1ad75c336e575a7ee60"


def digest(stream):
    with stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def restore(folder, target, manifest):
    if digest((folder / DB_ZIP).open("rb")) != DB_DIGEST or digest((folder / PE).open("rb")) != PE_DIGEST:
        raise ValueError("Database archive or PuntersEdge source checksum mismatch")
    source = {SEPT: digest((folder / SEPT).open("rb"))}
    for name in RAW_BUNDLES:
        with ZipFile(folder / name) as bundle:
            for member in bundle.namelist():
                if member == "SOURCE.txt":
                    continue
                if member not in manifest or member in source:
                    raise ValueError(f"Unexpected or duplicate source file: {member}")
                source[member] = digest(bundle.open(member))
    if source != manifest:
        raise ValueError("Original publisher bytes differ from the pinned manifest")
    with ZipFile(folder / DB_ZIP) as z, (target / DB_MEMBER).open("xb") as out:
        with z.open(DB_MEMBER) as archived:
            shutil.copyfileobj(archived, out)
    db = target / DB_MEMBER
    with sqlite3.connect(f"file:{db.resolve()}?mode=ro", uri=True) as conn:
        integrity = conn.execute("PRAGMA integrity_check").fetchall()
        counts = conn.execute("SELECT country, count(distinct WIN_MARKET_ID), count(*) "
                              "FROM exchange_runner GROUP BY country").fetchall()
        dates = conn.execute("SELECT min(date), max(date), count(distinct substr(date,1,7)) "
                             "FROM exchange_runner").fetchone()
    if integrity != [("ok",)] or counts != [("AU",116498,1128760),("NZ",16029,169653)] or dates != ("2020-01-01","2026-10-31",82):
        raise ValueError("Restored SQLite failed integrity, country or chronology check")
    return dict(raw_publisher_files=len(source), pe_sha256=PE_DIGEST, sqlite_zip_sha256=DB_DIGEST,
                sqlite_sha256=digest(db.open("rb")), integrity=integrity[0][0], countries=counts, dates=dates)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("backup_folder", type=Path)
    p.add_argument("manifest", type=Path)
    p.add_argument("new_output_directory", type=Path)
    args = p.parse_args()
    args.new_output_directory.mkdir(mode=0o700, exist_ok=False)
    print(json.dumps(restore(args.backup_folder, args.new_output_directory,
                             json.loads(args.manifest.read_text())["sources"]), indent=2))
