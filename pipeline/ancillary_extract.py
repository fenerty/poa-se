"""Read pinned Medicare Worksheet C Part I, preserving exact numeric CSV locations."""
from concurrent.futures import ProcessPoolExecutor
import csv
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import duckdb

from pipeline.investigations import ROOT, checked, load, need
from pipeline.statements import matches

RAW = ROOT/"data/raw/ancillary-worksheets"
PATTERN = re.compile(rb',C000001,(?:[01]\d{4}|20000),00[678]00,[^\r\n]+')


def extract(meta):
    year = meta["year"]
    path = checked(meta)
    RAW.mkdir(parents=True, exist_ok=True)
    output = RAW/f"c-{year}.parquet"
    with TemporaryDirectory() as folder, ZipFile(path) as archive, duckdb.connect(config={"threads":1}) as db:
        temp = Path(folder)/"source.csv"
        name, = [s for s in archive.namelist() if s.lower().endswith("_nmrc.csv")]
        with archive.open(name) as src, temp.open("w", newline="") as dest:
            writer = csv.writer(dest)
            for pos, (report, _, line, col, amount) in matches(src, PATTERN):
                writer.writerow((report, int(line), int(col[:3]), int(amount), pos))
        db.read_csv(str(temp), columns={"report":"VARCHAR","line":"INTEGER","col":"INTEGER",
                                        "amount":"BIGINT","nmrc":"INTEGER"}, header=False,
                    auto_detect=False, delimiter=",").create_view("raw")
        need(db.sql("SELECT count(*)=count(DISTINCT (report,line,col)) FROM raw").fetchone()[0],
             "Duplicate Worksheet C coordinates")
        table = db.sql("SELECT * FROM raw ORDER BY nmrc")
        table.to_parquet(str(output), compression="zstd")
        print(year, db.sql("SELECT count(*) FROM raw").fetchone()[0], flush=True)


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as pool:
        list(pool.map(extract, reversed(load("config/worksheet.lock.json")["editions"])))
