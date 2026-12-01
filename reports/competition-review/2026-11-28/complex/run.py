"""Differential test of compound stock-slot-v1 queries on the locked raw snapshot."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import duckdb

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "scripts/doris"))
from project_matrix_reference import load, render
from project_portable_decimal import adapt_compiler_sql, install_semantic_views
from project_rank_reference import reference

CONTEXTS = [
    ("2018-08-20", "沪", "600000"),
    ("2025-01-02", "深", "000001"),
    ("2026-04-14", "沪|深|京", "600000"),
]
# Largest dependency: EXIST over 20 observations of a 5-observation MA needs 24.
LOOKBACK = 28
JAR = ROOT / "target/dsl-doris-compiler.jar"
DDL = ROOT / "data/doris/ddl/002_semantic_view.sql"


def rules(target):
    def field(metric):
        return dict(kind="field", metric=metric)

    def rank(metric, direction):
        return dict(kind="rank", metric=metric, direction=direction)

    def window(kind, n):
        return dict(kind=kind, n=n)

    def count(mode, metric, n, op, threshold, count_op=">=", **extra):
        return dict(kind="count", mode=mode, metric=metric, n=n, op=op,
                    threshold=threshold, countOp=count_op, **extra)

    close, opening, net, vol = map(field, ("close", "open", "net", "volume"))
    lookup = dict(kind="query", keyword=target, metric="close")
    absent = dict(kind="query", keyword="NO_SUCH_SECURITY", metric="close")
    ma5, ma12, rsi = window("ma", 5), window("ma", 12), window("rsi", 6)
    up, down = dict(kind="cross_above"), dict(kind="cross_down")
    pos, high, low = window("position", 7), window("record_high", 9), window("record_low", 9)
    by_volume = rank("volume", "desc:row_number")
    by_price = rank("close", "asc:dense_rank")
    by_funds = rank("net", "desc:rank")

    # Each row defines calls, final predicate, optional THEN prefilter and row limit.
    return [
        ("ma-crossover-flow", [ma5, ma12, net, close, opening],
         ("and", ("callcmp", 0, ">", 1), ("or", ("cmp", 2, ">", 0), ("callcmp", 3, ">", 4))), None, None),
        ("price-position-volume", [pos, close, opening, vol],
         ("and", ("cmp", 0, "=", "高"), ("and", ("callcmp", 1, ">", 2), ("cmp", 3, ">", 1000000))), None, None),
        ("extreme-reversal", [high, low, down, up],
         ("or", ("and", ("cmp", 0, "=", True), ("cmp", 2, "=", True)),
                ("and", ("cmp", 1, "=", True), ("cmp", 3, "=", True))), None, None),
        ("rsi-ma-turn", [rsi, ma5, close, net],
         ("and", ("cmp", 0, ">", 47), ("and", ("callcmp", 2, ">=", 1), ("cmp", 3, ">", 0))), None, None),
        ("sum-price-and-lookup", [close, opening, lookup, vol],
         ("and", ("sumcmp", 0, 1, 30), ("and", ("callcmp", 0, ">", 2), ("cmp", 3, ">", 100000))), None, None),
        ("lookup-null-fallback", [close, absent, ma5, net],
         ("or", ("callcmp", 0, ">", 1), ("and", ("callcmp", 0, ">", 2), ("cmp", 3, "<", 0))), None, None),
        ("lookup-null-conjunction", [close, absent, ma5, net],
         ("and", ("callcmp", 0, ">", 1), ("or", ("callcmp", 0, ">", 2), ("cmp", 3, "<", 0))), None, None),
        ("consecutive-breakout", [count("CONS", "volume", 3, ">", 100000), high, net],
         ("and", ("cmp", 0, "=", True), ("or", ("cmp", 1, "=", True), ("cmp", 2, ">", 0))), None, None),
        ("exact-flow-streak-rank", [count("CONS", "net", 2, ">", 0, "="), close, opening, by_volume],
         ("cmp", 3, "<=", 17), ("and", ("cmp", 0, "=", True), ("callcmp", 1, ">=", 2)), 11),
        ("frequency-ma-rank", [count("EXIST", "close", 6, ">", 10, base=ma5), close, lookup, by_price],
         ("cmp", 3, "<=", 12), ("and", ("cmp", 0, "=", True), ("callcmp", 1, ">=", 2)), 9),
        ("exact-frequency-cross", [count("EXIST", "net", 7, "<", 0, "="), up, rsi],
         ("and", ("cmp", 0, "=", True), ("or", ("cmp", 1, "=", True), ("cmp", 2, ">=", 51))), None, None),
        ("rsi-position-funds-rank", [rsi, pos, net, by_funds],
         ("cmp", 3, "<=", 21), ("and", ("cmp", 0, ">", 45),
                                  ("or", ("cmp", 1, "=", "低"), ("cmp", 2, ">", 0))), 13),
        ("two-ranks-after-price-filter", [close, ma5, vol, by_price, by_volume],
         ("and", ("cmp", 3, "<=", 60), ("cmp", 4, "<=", 100)),
         ("and", ("callcmp", 0, ">=", 1), ("cmp", 2, ">", 10000)), 19),
        ("lookup-flow-volume-rank", [close, lookup, net, vol, by_volume],
         ("cmp", 4, "<=", 27), ("and", ("callcmp", 0, ">", 1),
                                  ("or", ("cmp", 2, "<", 0), ("cmp", 3, ">", 5000000))), 17),
        ("interval-and-rsi-rank", [close, ma5, ma12, rsi, by_price],
         ("cmp", 4, "<=", 22), ("and", ("and", ("callcmp", 0, ">=", 1), ("callcmp", 0, "<", 2)),
                                 ("cmp", 3, "<", 60)), 15),
        ("funds-or-cross_then-price-rank", [net, close, opening, down, vol, by_price],
         ("cmp", 5, "<=", 14), ("or", ("and", ("cmp", 0, "<", 0), ("callcmp", 1, "<", 2)),
                                ("and", ("cmp", 3, "=", True), ("cmp", 4, ">", 1000000))), 10),
    ]


def suite():
    for day, market, target in CONTEXTS:
        for name, calls, expr, pre, limit in rules(target):
            case = dict(name=name, date=day, market=market, calls=calls, expr=expr)
            dsl = render(expr, calls, day, market)
            if pre is not None:
                case["pre"] = pre
                dsl = render(pre, calls, day, market) + " then " + dsl
            if limit is not None:
                case["limit"] = limit
                dsl += f" limit 0,{limit}"
            yield dict(case, dsl=dsl)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def prepare(con, database, day):
    con.execute("SET threads=3")
    con.execute("SET memory_limit='1GB'")
    # Attach just long enough to materialize input rows. UDFs run in memory only.
    con.execute("ATTACH '" + str(database).replace("'", "''") + "' AS src (READ_ONLY)")
    con.execute("CREATE SCHEMA newzl")
    con.execute("""CREATE TEMP TABLE eligible AS SELECT mktcode,tgtcode FROM src.newzl.hsj_stock_hq_basic
                   WHERE bizdate = CAST(? AS DATE)""", [day])
    con.execute("""CREATE TEMP TABLE keys AS
                   SELECT mktcode,tgtcode,bizdate FROM src.newzl.hsj_stock_hq_basic JOIN eligible USING(mktcode,tgtcode)
                   WHERE bizdate <= CAST(? AS DATE)
                   QUALIFY row_number() OVER (PARTITION BY mktcode,tgtcode ORDER BY bizdate DESC) <= ?""", [day, LOOKBACK])
    for table in ("hsj_stock_hq_basic", "hsj_stock_hq_ext"):
        con.execute(f"CREATE TABLE newzl.{table} AS SELECT t.* FROM src.newzl.{table} t JOIN keys USING(mktcode,tgtcode,bizdate)")
    con.execute("CREATE TABLE newzl.hsj_stock_code_info AS SELECT * FROM src.newzl.hsj_stock_code_info")
    con.execute("DETACH src")
    return install_semantic_views(con, DDL.read_text().replace("USE newzl;", ""))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", required=True, type=Path)
    parser.add_argument("--build-report", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    database = args.database.resolve()
    build = json.loads(args.build_report.read_bytes())
    db_hash = digest(database)
    if build["databaseIdentity"]["sha256"] != db_hash or build["buildStatus"] != "PASS":
        raise ValueError("Raw reference identity mismatch")
    cases = list(suite())
    if len({c["dsl"] for c in cases}) != len(cases):
        raise ValueError("Duplicate test input")
    write(args.out / "matrix.json", cases)
    summary = dict(engine="DuckDB " + duckdb.__version__, nativeDorisRun=False, rawDatabaseSha256=db_hash,
                   snapshot=build["snapshotId"], manifestSha256=build["manifestSha256"], jarSha256=digest(JAR),
                   retainedObservationsPerSecurity=LOOKBACK, cases=[])
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "case.dsl"
        for day, _, _ in CONTEXTS:
            with duckdb.connect(str(database), read_only=True) as raw:
                raw.execute("SET threads=3")
                raw.execute("SET memory_limit='1GB'")
                source = load(raw, day, LOOKBACK)
            with duckdb.connect() as con:
                prepare(con, database, day)
                for case in (c for c in cases if c["date"] == day):
                    name = case["name"]
                    result = dict(case=name, date=day, dsl=case["dsl"], status="ERROR")
                    try:
                        expected = reference(case, source)["rows"]
                        result["expected"] = expected
                        path.write_text(case["dsl"], encoding="utf-8")
                        compiled = subprocess.run(["java", "-jar", str(JAR), "compile-stock-slot-sql", str(path),
                                                   "--format", "json"], capture_output=True, encoding="utf-8", timeout=30)
                        if compiled.returncode:
                            raise ValueError(compiled.stderr.strip())
                        plan = json.loads(compiled.stdout)
                        portable = adapt_compiler_sql(con, plan["sql"]).replace(chr(96), '"').replace("DATE_FORMAT(", "STRFTIME(")
                        result.update(sql=plan["sql"], executedSql=portable, bindings=plan["bindings"])
                        actual = [[str(m), code] for m, code in con.execute(portable, plan["bindings"]).fetchall()]
                        result["actual"] = actual
                        result["status"] = "PASS" if actual == expected else "MISMATCH"
                        if actual != expected:
                            result["firstDifference"] = next(i for i in range(max(len(actual), len(expected)))
                                                             if actual[i:i+1] != expected[i:i+1])
                    except Exception as exc:
                        result["error"] = str(exc)
                    artifact = f"{day}-{name}.json"
                    write(args.out / artifact, result)
                    summary["cases"].append(dict(name=name, date=day, status=result["status"], artifact=artifact,
                                                 expected=len(result.get("expected", [])), actual=len(result.get("actual", []))))
                    print(day, name, result["status"], result.get("error", "")[:160], flush=True)
    summary["passed"] = sum(x["status"] == "PASS" for x in summary["cases"])
    summary["total"] = len(cases)
    write(args.out / "summary.json", summary)
    return 0 if summary["passed"] == len(cases) else 1


if __name__ == "__main__":
    sys.exit(main())
