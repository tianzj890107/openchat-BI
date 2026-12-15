#!/usr/bin/env python3
"""执行一条只读 SQL 并生成可复核的执行记录（JSON + Markdown + CSV）。

用法::

    .venv/bin/python scripts/record_sql_execution.py \
        "docs/亿纬锂能/xxx.sql" --repeat 2 --explain

连接参数默认读取环境变量 PROCESS360_PG_HOST/PORT/DATABASE/USER/PASSWORD/SCHEMA，
也可用 --host/--port/--dbname/--user/--password/--schema 覆盖。
记录中不写入密码。
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import os
import sys
import time
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _load_dotenv() -> None:
    try:
        from dotenv import load_dotenv
    except Exception:  # noqa: BLE001 - dotenv 可选
        return
    load_dotenv(ROOT / ".env", override=False)


def _norm(value):
    if isinstance(value, Decimal):
        return format(value.normalize(), "f")
    if isinstance(value, dt.datetime):
        return value.isoformat(sep=" ")
    if isinstance(value, (dt.date, dt.time)):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(k): _norm(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_norm(v) for v in value]
    if isinstance(value, bytes):
        return value.hex()
    return value


def _canonical(value) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _fmt(value) -> str:
    if value is None or value == "":
        return "—"
    if isinstance(value, (int, float, Decimal)):
        number = float(value)
        if abs(number) >= 10000:
            return f"{number:,.0f}"
        return f"{number:,.4f}".rstrip("0").rstrip(".")
    return str(value)


def _connect(args):
    import psycopg
    from psycopg.rows import dict_row

    password = args.password or os.environ.get("PROCESS360_PG_PASSWORD", "")
    if not password:
        raise SystemExit("缺少数据库密码：设置 PROCESS360_PG_PASSWORD 或传 --password")
    return psycopg.connect(
        host=args.host or os.environ.get("PROCESS360_PG_HOST", ""),
        port=int(args.port or os.environ.get("PROCESS360_PG_PORT", "5432")),
        dbname=args.dbname or os.environ.get("PROCESS360_PG_DATABASE", ""),
        user=args.user or os.environ.get("PROCESS360_PG_USER", ""),
        password=password,
        row_factory=dict_row,
        connect_timeout=15,
    )


def _session_info(conn) -> dict:
    row = conn.execute(
        "SELECT version() AS server_version, current_user AS db_user,"
        " current_database() AS database, current_schema() AS schema,"
        " current_setting('default_transaction_isolation') AS default_isolation"
    ).fetchone()
    return dict(row or {})


def _run_once(conn, sql: str, schema: str, timeout: str) -> dict:
    started_at = dt.datetime.now(dt.timezone(dt.timedelta(hours=8)))
    conn.execute("BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
    try:
        conn.execute(f"SET LOCAL statement_timeout = '{timeout}'")
        conn.execute(f"SET LOCAL search_path TO {schema}")
        snap = conn.execute(
            "SELECT txid_current_snapshot()::text AS snapshot,"
            " pg_backend_pid() AS backend_pid, clock_timestamp() AS snapshot_at,"
            " current_setting('transaction_isolation') AS isolation"
        ).fetchone()
        started = time.perf_counter()
        rows = conn.execute(sql).fetchall()
        duration = time.perf_counter() - started
        conn.execute("ROLLBACK")
    except Exception:
        try:
            conn.execute("ROLLBACK")
        except Exception:  # noqa: BLE001
            pass
        raise
    finished_at = dt.datetime.now(dt.timezone(dt.timedelta(hours=8)))
    normalized = [_norm(r) for r in rows]
    row_hashes = [_sha(_canonical(r)) for r in normalized]
    return dict(
        startedAt=started_at.isoformat(timespec="seconds"),
        finishedAt=finished_at.isoformat(timespec="seconds"),
        durationSeconds=round(duration, 3),
        rowCount=len(normalized),
        snapshot=(snap or {}).get("snapshot"),
        isolation=(snap or {}).get("isolation"),
        snapshotAt=(snap or {}).get("snapshot_at").isoformat() if (snap or {}).get("snapshot_at") else None,
        backendPid=(snap or {}).get("backend_pid"),
        resultHash=_sha(_canonical(normalized)),
        rows=normalized,
        rowHashes=row_hashes,
    )


def _explain(conn, sql: str, schema: str, timeout: str) -> dict:
    conn.execute("BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
    try:
        conn.execute(f"SET LOCAL statement_timeout = '{timeout}'")
        conn.execute(f"SET LOCAL search_path TO {schema}")
        plan = conn.execute(f"EXPLAIN (ANALYZE, BUFFERS, VERBOSE FALSE, FORMAT JSON) {sql}").fetchone()
        conn.execute("ROLLBACK")
    except Exception:
        try:
            conn.execute("ROLLBACK")
        except Exception:  # noqa: BLE001
            pass
        raise
    value = list(plan.values())[0] if plan else None
    item = value[0] if isinstance(value, list) and value else (value or {})
    root = item.get("Plan") or {}
    nodes = []

    def walk(node, depth=0):
        if not isinstance(node, dict):
            return
        actual = float(node.get("Actual Total Time") or 0)
        children = node.get("Plans") or []
        child_time = sum(float(c.get("Actual Total Time") or 0) for c in children)
        nodes.append(dict(
            node=node.get("Node Type"),
            relation=node.get("Relation Name") or node.get("CTE Name") or "",
            depth=depth,
            actualTotalMs=round(actual, 3),
            selfMs=round(max(actual - child_time, 0.0), 3),
            actualRows=node.get("Actual Rows"),
            planRows=node.get("Plan Rows"),
        ))
        for child in children:
            walk(child, depth + 1)

    walk(root)
    nodes.sort(key=lambda n: n["selfMs"], reverse=True)
    return dict(
        planningMs=round(float(item.get("Planning Time") or 0), 3),
        executionMs=round(float(item.get("Execution Time") or 0), 3),
        rootNode=root.get("Node Type"),
        rootActualRows=root.get("Actual Rows"),
        topNodes=nodes[:12],
        planJson=item,
    )


def _write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        columns = list(rows[0].keys())
        writer.writerow(columns)
        for row in rows:
            writer.writerow([row.get(c) for c in columns])


def _write_markdown(path: Path, record: dict) -> None:
    env = record["environment"]
    lines = [
        f"# 执行记录 · {record['sql']['name']}",
        "",
        f"- 执行时间：{record['runs'][0]['startedAt']} ～ {record['runs'][0]['finishedAt']}（Asia/Shanghai）",
        f"- 数据源：`{env['database']}` / `{env['schema']}` @ {env['host']}:{env['port']}（user={env['db_user']}）",
        f"- 服务端：{env['server_version'].split(',')[0]}",
        f"- 事务：{record['runs'][0].get('isolation')} · READ ONLY · statement_timeout={record['statementTimeout']}",
        f"- SQL 文件：`{record['sql']['path']}`（sha256 `{record['sql']['sha256'][:16]}…`，{record['sql']['bytes']} 字节）",
        f"- 结果：{record['runs'][0]['rowCount']} 行 · 结果指纹 `{record['runs'][0]['resultHash'][:16]}…`",
        f"- 复跑：{'一致' if record['deterministic'] else '不一致'}（共 {len(record['runs'])} 次，逐次指纹见 JSON）",
        "",
        "## 逐指标结果与行指纹",
        "",
        "| # | 指标 | 名称 | 金额亿元 | 电量GWh | 数量 | 比率 | 天数 | 状态 | 行指纹 |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for index, (row, row_hash) in enumerate(zip(record["runs"][0]["rows"], record["runs"][0]["rowHashes"]), 1):
        lines.append(
            f"| {index} | {row.get('指标编码')} | {row.get('指标名称')} | {_fmt(row.get('金额亿元'))} |"
            f" {_fmt(row.get('电量GWh'))} | {_fmt(row.get('数量'))} | {_fmt(row.get('比率'))} |"
            f" {_fmt(row.get('天数'))} | {row.get('计算状态')} | `{row_hash[:12]}` |"
        )
    plan = record.get("explain")
    if plan:
        lines += [
            "",
            "## 执行计划（EXPLAIN ANALYZE 摘要）",
            "",
            f"- 规划耗时：{plan['planningMs']} ms · 执行耗时：{plan['executionMs']} ms · 顶层节点：{plan['rootNode']} · 实际行数：{plan['rootActualRows']}",
            "",
            "| 节点 | 关系/CTE | 深度 | 实际总耗时 ms | 自身耗时 ms | 实际行数 | 计划行数 |",
            "|---|---|---|---|---|---|---|",
        ]
        for node in plan["topNodes"]:
            lines.append(
                f"| {node['node']} | {node['relation'] or '—'} | {node['depth']} | {node['actualTotalMs']} |"
                f" {node['selfMs']} | {node['actualRows']} | {node['planRows']} |"
            )
        lines += ["", "> EXPLAIN ANALYZE 会在同一快照口径下重新执行一次语句，仅用于采集计划耗时，不改变已记录结果。"]
    lines += [
        "",
        "## 复核方式",
        "",
        "1. 用同一份 SQL 文件、同一观察时点重跑：`record['runs'][*].resultHash` 应一致。",
        "2. 任一行可用 `rowHashes` 与 CSV 对应行比对；整表用 `resultHash` 比对。",
        "3. 记录未保存数据库密码；连接参数见环境变量 `PROCESS360_PG_*`。",
        "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sql", help="要执行的只读 SQL 文件")
    parser.add_argument("--out-dir", default=None, help="输出目录，默认与 SQL 同目录")
    parser.add_argument("--out-stem", default=None, help="输出文件前缀，默认取 SQL 文件名")
    parser.add_argument("--csv", default=None, help="结果 CSV 路径，默认 <stem>_结果.csv")
    parser.add_argument("--repeat", type=int, default=2, help="重复执行次数，用于校验结果一致性")
    parser.add_argument("--timeout", default="180s", help="statement_timeout")
    parser.add_argument("--schema", default=None)
    parser.add_argument("--host", default=None)
    parser.add_argument("--port", default=None)
    parser.add_argument("--dbname", default=None)
    parser.add_argument("--user", default=None)
    parser.add_argument("--password", default=None, help="不建议命令行传密码，优先用环境变量")
    parser.add_argument("--explain", action="store_true", help="额外执行 EXPLAIN ANALYZE 采集计划")
    args = parser.parse_args()

    _load_dotenv()
    sql_path = Path(args.sql).resolve()
    raw = sql_path.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[3:]
    sql_text = raw.decode("utf-8")
    schema = args.schema or os.environ.get("PROCESS360_PG_SCHEMA", "ded_public")
    out_dir = Path(args.out_dir).resolve() if args.out_dir else sql_path.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = args.out_stem or sql_path.stem
    record_path = out_dir / f"{stem}_执行记录.json"
    markdown_path = out_dir / f"{stem}_执行记录.md"
    csv_path = Path(args.csv).resolve() if args.csv else out_dir / f"{stem}_结果.csv"

    conn = _connect(args)
    environment = _session_info(conn)
    conn.commit()
    environment.update(
        host=args.host or os.environ.get("PROCESS360_PG_HOST", ""),
        port=int(args.port or os.environ.get("PROCESS360_PG_PORT", "5432")),
        schema=schema,
    )

    runs = []
    for index in range(max(args.repeat, 1)):
        run = _run_once(conn, sql_text, schema, args.timeout)
        run["index"] = index + 1
        runs.append(run)

    explain = _explain(conn, sql_text, schema, args.timeout) if args.explain else None
    conn.close()
    # 只有第一次执行保留完整行快照，后续执行保留逐行指纹即可复核一致性。
    for run in runs[1:]:
        run.pop("rows", None)

    record = dict(
        generatedAt=dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).isoformat(timespec="seconds"),
        sql=dict(name=sql_path.name, path=str(sql_path), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()),
        environment=environment,
        statementTimeout=args.timeout,
        deterministic=len({r["resultHash"] for r in runs}) == 1,
        runs=runs,
        explain=explain,
    )
    _write_csv(csv_path, runs[0]["rows"])
    record_path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    _write_markdown(markdown_path, record)
    print(json.dumps(dict(
        rows=runs[0]["rowCount"],
        deterministic=record["deterministic"],
        resultHash=runs[0]["resultHash"],
        record=str(record_path),
        markdown=str(markdown_path),
        csv=str(csv_path),
        durations=[r["durationSeconds"] for r in runs],
        explainMs=(explain or {}).get("executionMs"),
    ), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
