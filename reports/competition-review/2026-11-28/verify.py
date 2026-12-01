"""Recheck a CSV oracle, archived Doris rows and a config-only stock-slot extension."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import platform
import re
import subprocess
import sys

import duckdb

ROOT = Path(__file__).resolve().parents[3]
ARCHIVE = ROOT / "reports/project-expanded/2026-10-05/matrix-stable"
MANIFEST = ROOT / "data/doris/snapshots/stock-20060104-20260414-v1/manifest.json"
JAR = ROOT / "target/dsl-doris-compiler.jar"
CASE = "date-2026-04-14-京"


def read(path):
    return json.loads(path.read_bytes())


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def require(value, description):
    if not value:
        raise ValueError(description)


def compile_case(out, name, source, registry=None, *, accepted=True):
    path = out / (name + ".dsl")
    path.write_text(source + "\n", encoding="utf-8")
    command = ["java", "-jar", str(JAR), "compile-stock-slot-sql", str(path), "--format", "json"]
    if registry:
        command += ["--registry", str(registry)]
    run = subprocess.run(command, capture_output=True, encoding="utf-8")
    (out / (name + ".stdout")).write_text(run.stdout, encoding="utf-8")
    (out / (name + ".stderr")).write_text(run.stderr, encoding="utf-8")
    save(out / (name + ".command.json"), {"command": command, "exitCode": run.returncode})
    require((run.returncode == 0) == accepted, name + " unexpected exit status")
    return json.loads(run.stdout) if accepted else run.stderr


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    manifest = read(MANIFEST)
    jar_hash = sha(JAR)
    files = {}
    for table, record in manifest["files"].items():
        path = args.data_root / record["relativePath"]
        files[table] = {"path": record["relativePath"], "bytes": path.stat().st_size,
                        "sha256": sha(path), "expectedSha256": record["sha256"]}
        require(files[table]["sha256"] == record["sha256"] and path.stat().st_size == record["bytes"], table)
    save(out / "source-hashes.json", files)
    cases = read(ARCHIVE / "matrix.json")
    expected = read(ARCHIVE / "independent-expected.json")
    checked = []
    for case in cases:
        name = case["name"]
        path = ARCHIVE / (re.sub(r'[<>:"/\\|?*]', '_', name) + ".json")
        actual = read(path)
        ok = actual["rows"] == expected[name]["rows"] and actual["truncated"] is False
        checked.append({"case": name, "rows": len(actual["rows"]), "match": ok,
                        "actualFile": path.name, "actualSha256": sha(path)})
        require(ok, name + " rows/order/truncation mismatch")
    require(len(cases) == len(expected) == len({case["name"] for case in cases}) == 67, "case coverage")
    save(out / "archive-row-checks.json", checked)

    case = next(item for item in cases if item["name"] == CASE)
    original = compile_case(out, "original", case["dsl"])
    raw_sql = """SELECT mktcode, tgtcode
FROM read_csv(?, header=true, all_varchar=true)
WHERE mktcode = '103' AND bizdate = '2026-04-14'
  AND CAST(NULLIF(closePx, '') AS BIGINT) > 10000
ORDER BY mktcode, tgtcode"""
    (out / "independent.sql").write_text(raw_sql + "\n", encoding="utf-8")
    with duckdb.connect(":memory:") as con:
        raw = [list(row) for row in con.execute(raw_sql, [str(args.data_root / files["hsj_stock_hq_basic"]["path"])]).fetchall()]
    save(out / "independent-rows.json", raw)
    actual = read(ARCHIVE / (CASE + ".json"))
    require(raw == expected[CASE]["rows"] == actual["rows"], "raw CSV independent result mismatch")

    registry = read(ROOT / "src/main/resources/stock-slot-registry-v1.json")
    metric = copy.deepcopy(next(m for m in registry["indicators"] if m["name"] == "收盘价"))
    metric.update(name="分计收盘价", aliases=[], unit="分", scale={"multiply": 100, "divide": 1})
    registry["indicators"].append(metric)
    config = out / "extension-registry.json"
    save(config, registry)
    source = case["dsl"].replace("收盘价", metric["name"]).replace("> 1", "> 100")
    denied = compile_case(out, "unregistered", source, accepted=False)
    expanded = compile_case(out, "registered", source, config)
    require("EXECUTION_INDICATOR_UNSUPPORTED" in denied and metric["name"] in denied, "expected diagnostic for unregistered indicator")
    require(re.search(r"\*\s*100\b", expanded["sql"]) and 100 in expanded["bindings"], "scale or threshold missing")
    # Expose only the columns used by this case, with their documented CSV units.
    # Two dates and all markets keep date and market predicates testable.
    view_sql = """CREATE TABLE newzl.v_hsj_stock_hq_basic AS
SELECT CAST(mktcode AS INTEGER) AS mktcode, tgtcode, bizdate,
       CAST(NULLIF(closePx, '') AS DECIMAL(25, 4)) / 10000 AS closePrice
FROM read_csv(?, header=true, all_varchar=true)
WHERE bizdate IN ('2026-04-13', '2026-04-14')"""
    (out / "portable-input.sql").write_text(view_sql + "\n", encoding="utf-8")
    with duckdb.connect(":memory:") as con:
        con.execute("CREATE SCHEMA newzl")
        con.execute(view_sql, [str(args.data_root / files["hsj_stock_hq_basic"]["path"])])
        for name, compiled in [("original", original), ("registered", expanded)]:
            sql = compiled["sql"].replace(chr(96), '"')
            (out / (name + ".portable.sql")).write_text(sql + "\n", encoding="utf-8")
            rows = [[str(market), code] for market, code in con.execute(sql, compiled["bindings"]).fetchall()]
            save(out / (name + ".portable-rows.json"), rows)
            require(rows == raw, name + " portable execution differs from raw CSV")
    require(sha(JAR) == jar_hash, "compiler JAR changed")
    record = read(ARCHIVE / "result.json")
    slowest = max(record["executions"], key=lambda e: e["totalMillis"])
    git = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True)
    save(out / "result.json", {
        "status": "PASS", "gitHead": git.stdout.strip() if git.returncode == 0 else None,
        "jarSha256": jar_hash, "manifestSha256": sha(MANIFEST), "system": platform.platform(),
        "python": sys.version, "duckdb": duckdb.__version__, "historicalJarSha256": record["jarSha256"],
        "archivedDorisExecutions": len(record["executions"]), "archivedCasesRowChecked": len(checked),
        "slowestArchivedCase": slowest["case"], "slowestArchivedTotalMillis": slowest["totalMillis"],
        "rawCsvExample": {"case": CASE, "dsl": case["dsl"], "rows": len(raw),
                          "currentSqlSha256": hashlib.sha256(original["sql"].encode()).hexdigest(),
                          "originalAndExtensionPortableRowsExactlyEqual": True,
                          "expectedAndArchivedActualExactlyEqual": True},
        "extension": {"changedJavaLines": 0, "sameJarBeforeAndAfter": True,
                      "defaultRegistryRejected": True, "extendedRegistryAccepted": True,
                      "scaledSqlAndBoundThresholdChecked": True},
        "currentLiveDorisExecuted": False})


if __name__ == "__main__":
    main()
