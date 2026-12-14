"""Registered ontology queries and evidence for the storage business data source."""
from __future__ import annotations

import datetime as dt
import hashlib
import re
import threading

from . import ontology as onto
from .queries import QueryRejected, classify, render

# assessment status → is_established (RUN05): true / false / unknown
STATUSES = {"成立": True, "未命中": False, "待核实": None, "无法判定": None, "不适用": None, "未评估": None}
_NEED_EVIDENCE = {"成立", "未命中"}
_NEED_REASON = {"待核实", "无法判定", "不适用"}
_ID = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_PERIOD_FIELDS = {"start_date": "start", "end_exclusive": "endExclusive", "observed_date": "observedDate"}


def _text(value, limit=400):
    return "" if value is None else str(value).strip()[:limit]


class RegisteredAnalysisSource:
    """Session-scoped data and evidence for the shared analytics tools."""

    def __init__(self, handoff=None, database_factory=None, config=None):
        self.config = config or onto.load_config()
        self.handoff = handoff
        self._database_factory = database_factory
        self._database = None
        self.lock = threading.RLock()
        self.scope = None
        self.allowed = set()
        self.queries = 0
        self.evidence = {}
        self.records = []
        self.seq = 0
        self.allow_queries = True

    # -- helpers ---------------------------------------------------------
    @property
    def budget(self):
        return self.config["budget"]

    def database(self):
        if self._database is None:
            if self._database_factory is None:
                from ..cockpit.opportunity_v2 import _database
                self._database_factory = _database
            self._database = self._database_factory()
        return self._database

    def next_id(self, prefix):
        self.seq += 1
        return f"{prefix}{self.seq:03d}"

    def versions(self):
        return dict(ontology=self.config["ontology"], configVersion=self.config["version"],
                    ontologySha256=self.config["source"]["sha256"][:16])

    def snapshot(self):
        with self.lock:
            return dict(versions=self.versions(), scope=self.scope, allowed=sorted(self.allowed),
                        queries=self.queries, evidence=self.evidence, records=self.records, seq=self.seq)

    def restore(self, snapshot):
        self.seq = snapshot.get("seq", 0)
        if snapshot.get("versions") == self.versions():
            self.scope = snapshot.get("scope")
            self.allowed = set(snapshot.get("allowed", []))
            self.queries = snapshot.get("queries", 0)
            self.evidence = snapshot.get("evidence", {})
            self.records = snapshot.get("records", [])

    # -- resolve_scope ---------------------------------------------------
    def resolve_scope(self, params):
        config = self.config
        anchors, unresolved, notes = [], [], []

        def add(code, source, text=""):
            kind = onto.element_kind(config, code)
            if kind in {"risks", "causes", "metrics"}:
                if not any(a["code"] == code for a in anchors):
                    item = config[kind][code]
                    anchors.append(dict(kind=kind[:-1], code=code, name=item.get("name", ""), source=source,
                                        activity=onto.activity_of(config, kind, code)))
                return True
            candidates = onto.match_by_name(config, text) if text else []
            unresolved.append(dict(code=code, text=text, source=source, candidates=candidates[:5]))
            return False

        # Route priority: trusted card / selected instance → explicit codes →
        # scenario words and metric semantics.
        handoff = self.handoff if params.get("use_handoff", True) else None
        if handoff:
            clause = handoff["clause"]
            add(clause["code"], "卡片条款", clause["title"])
            for code in clause.get("linkedRisks") or []:
                add(code, "卡片关联风险")
            for sibling in handoff.get("siblings") or []:
                add(sibling["code"], "同卡片条款", sibling["title"])
        for code in params.get("anchor_codes") or []:
            add(_text(code, 40), "明确编码")
        phrase = _text(params.get("question"), 300)
        if not anchors and phrase:
            for candidate in onto.match_by_name(config, phrase)[:5]:
                unresolved.append(dict(text=phrase, source="场景词", candidates=[candidate]))
        if not anchors and not unresolved and self.scope and not params.get("primary_code"):
            current = self.scope.get("primary") or {}
            if current.get("code"):
                add(current["code"], "已确认范围")
        primary = _text(params.get("primary_code"), 40) or (anchors[0]["code"] if anchors else "")
        if primary and not any(a["code"] == primary for a in anchors):
            add(primary, "明确编码")
        main = next((a for a in anchors if a["code"] == primary), None)
        if main is None:
            return dict(status="needs_clarification",
                        message="未能在全局本体中定位到风险、根因或指标；请从候选中确认一个，或给出明确编码。",
                        unresolved=unresolved, versions=self.versions())

        # Period: explicit request, then the confirmed card filter.
        start, end = _text(params.get("period_start"), 10), _text(params.get("period_end_exclusive"), 10)
        source = "用户明确期间"
        card_period = _text((handoff or {}).get("period"), 10)
        if bool(start) != bool(end):
            return dict(status="needs_period", message="请补全起止日期。")
        if not (start and end):
            year = _text(params.get("year"), 4) or card_period[:4]
            source = "用户明确年度" if _text(params.get("year"), 4) else "卡片筛选"
            if re.fullmatch(r"\d{4}", year or "") and 0 < int(year) < 9999:
                start, end = f"{year}-01-01", f"{int(year) + 1}-01-01"
            elif not year and self.scope:
                previous = self.scope.get("period") or {}
                start, end = previous.get("start"), previous.get("endExclusive")
                source = "本会话已确认期间"
        period = None
        if start and end:
            previous = (self.scope or {}).get("period") or {}
            observed = (_text(params.get("observed_date"), 10)
                        or (previous.get("observedDate") if source == "本会话已确认期间" else "")
                        or _text((handoff or {}).get("measurementDate"), 10) or dt.date.today().isoformat())
            try:
                if dt.date.fromisoformat(end) <= dt.date.fromisoformat(start):
                    raise ValueError
                dt.date.fromisoformat(observed)
            except ValueError:
                return dict(status="needs_clarification", message="期间不合法：需要 YYYY-MM-DD，且结束日晚于开始日。",
                            versions=self.versions())
            period = dict(start=start, endExclusive=end, observedDate=observed, source=source,
                          semantics="统计期间为 [start, endExclusive)；observedDate 是观察日")
            if card_period and source.startswith("用户") and card_period[:4] != start[:4]:
                notes.append(f"显式期间与卡片期间 {card_period} 不一致：这是重开分析，卡片上的数值不再适用。")
        activity = config["activities"].get(main["activity"]) or {}
        with self.lock:
            previous = self.scope_ref()
            self.scope = dict(primary=main, anchors=anchors, period=period, activity=main["activity"],
                              channel=_text(params.get("channel"), 12) or "金额与电量分别判断")
            allowed = {index for anchor in anchors
                       for index in onto.allowed_queries(config, anchor["kind"] + "s", anchor["code"])}
            if previous != self.scope_ref():
                self.allowed = allowed
                self.queries = 0
            else:
                self.allowed |= allowed
        return dict(
            status="ok" if period else "needs_period",
            message="" if period else "缺少统计期间：请询问用户年度或起止日期后再取数。",
            activity=dict(code=activity.get("code", ""), name=activity.get("name", ""),
                          process=activity.get("process", ""), processName=activity.get("processName", ""),
                          role=activity.get("role", ""), boundary=activity.get("boundary", "")),
            primary=main, anchors=anchors, unresolved=unresolved, period=period,
            channel=self.scope["channel"], notes=notes, versions=self.versions(),
            permission=dict(scope="服务只读账号可见范围", note="当前未接入按组织、客户的行级权限，结果不代表个人授权范围"),
            budget=dict(self.budget, usedQueries=self.queries))

    def scope_ref(self):
        scope = self.scope or {}
        period = scope.get("period") or {}
        return {**{field: period.get(field) for field in _PERIOD_FIELDS.values()},
                "anchor": (scope.get("primary") or {}).get("code"), "channel": scope.get("channel")}

    def evidence_in_scope(self, item):
        if not item:
            return False
        if "scope" in item:
            return item["scope"] == self.scope_ref()
        # Existing PG snapshots predate the explicit evidence scope. Query
        # registration and saved period parameters remain available on them.
        period = (self.scope or {}).get("period") or {}
        bound = item.get("parameters") or {}
        return item.get("queryIndex") in self.allowed and all(
            period.get(field) == bound[key] for key, field in _PERIOD_FIELDS.items() if key in bound
        )

    # -- get_subgraph ----------------------------------------------------
    def get_subgraph(self, params):
        code = _text(params.get("code"), 40) or ((self.scope or {}).get("primary") or {}).get("code", "")
        kind = onto.element_kind(self.config, code)
        if kind not in {"risks", "causes", "metrics"}:
            return dict(status="not_found", message=f"全局本体中没有风险、根因或指标 {code}")
        graph = onto.subgraph(self.config, kind, code)
        queries = onto.allowed_queries(self.config, kind, code)
        relations = [dict(code=item["code"], name=item["name"], source=item["sourceName"], target=item["targetName"],
                          cardinality=item["cardinality"], enabled=item["enabled"],
                          disabledReason=item["disabledReason"])
                     for item in self.config["relations"].values()]
        if kind == "risks" and len(graph["candidateCauses"]) > self.budget["maxCausesPerRound"]:
            graph["note"] = f"每轮最多并行评估 {self.budget['maxCausesPerRound']} 个候选根因，其余标记未评估。"
        return dict(status="ok", subgraph=graph,
                    queries=[onto.query_card(self.config, index) for index in queries],
                    relations=[r for r in relations if r["enabled"]],
                    candidateRelations=[r["code"] for r in relations if not r["enabled"]],
                    versions=self.versions())

    # -- execute_query ---------------------------------------------------
    def execute_query(self, params):
        index = _text(params.get("query_index"), 20)
        if not self.allow_queries:
            return dict(status="blocked", message="卡片交接首轮仅确认分析范围，请等待用户选择。")
        if self.scope is None:
            return dict(status="rejected", message="先调用 Ontology-SemanticQuery 确定分析范围。")
        query = self.config["queries"].get(index)
        if not query:
            return dict(status="rejected", message=f"未登记的查询：{index}")
        if query["gate"] != "enabled":
            return dict(status="blocked", queryIndex=index, gate=query["gate"],
                        message=query.get("gateReason") or "该查询未启用", note="保留为未取数项，不得用其他数据替代。")
        if index not in self.allowed:
            return dict(status="rejected", queryIndex=index,
                        message="该查询不在当前范围的子图内；先对相关风险、根因或指标调用 Ontology-EntityDescribe。")
        supplied = dict(params.get("params") or {})
        period = self.scope.get("period") or {}
        needs_period = query["mode"] == "template" or any(
            name in {"start_date", "end_exclusive"} for name in onto.query_card(self.config, index)["parameters"])
        if needs_period and not period:
            return dict(status="needs_period", queryIndex=index, message="请确认统计期间后再取数。")
        for key, field in _PERIOD_FIELDS.items():
            if key in supplied and supplied[key] != period.get(field):
                return dict(status="rejected", queryIndex=index, message="查询期间与当前分析范围不一致，请先确认新范围。")
        if needs_period:
            supplied.update(start_date=period["start"], end_exclusive=period["endExclusive"])
        if query["mode"] == "template":
            if set(supplied) - set(_PERIOD_FIELDS):
                return dict(status="rejected", queryIndex=index, message="此登记模板仅支持期间与观察日，请选择带所需筛选条件的查询。")
            supplied["observed_date"] = period["observedDate"]
        scope = self.scope_ref()
        with self.lock:
            if self.queries >= self.budget["maxQueries"]:
                return dict(status="budget_exhausted",
                            message=f"本范围的查询预算（{self.budget['maxQueries']} 次）已用尽；保留已核实结果，其余标记未评估。")
            self.queries += 1
            used = self.queries
        try:
            database = self.database()
            schema = getattr(getattr(database, "config", None), "schema", "ded_public") or "ded_public"
            sql, values, effective, notes = render(self.config, index, supplied, schema)
        except QueryRejected as exc:
            return dict(status="rejected", queryIndex=index, message=str(exc), budgetUsed=used)
        except Exception as exc:  # noqa: BLE001 - configuration, reported without detail
            return dict(status="unavailable", queryIndex=index, message=f"只读数据库不可用：{type(exc).__name__}")
        limit = 2000
        try:
            with database.snapshot() as reader:
                result = reader.run(sql, values or None, max_rows=limit)
        except Exception as exc:  # noqa: BLE001 - classified, never retried with other SQL
            name = type(exc).__name__
            text = str(exc)
            status = ("timeout" if "timeout" in text.lower() or "Timeout" in name or "QueryCanceled" in name
                      else "denied" if "permission" in text.lower() or "InsufficientPrivilege" in name
                      else "error")
            return dict(status=status, queryIndex=index, message="储能只读查询未完成。", budgetUsed=used,
                        note="保留为未取数项并记录原因。")
        rows = [dict(row) for row in result.rows]
        metric_columns = [item["column"] for item in query.get("outputs") or []
                          if item.get("role") == "指标输出" and item.get("column")]
        quality = classify(rows, result.truncated, metric_columns)
        with self.lock:
            evidence_id = self.next_id("E")
            self.evidence[evidence_id] = dict(
                id=evidence_id, kind="query", queryIndex=index, queryKey=query["key"], sha256=query["sha256"],
                sqlHash=hashlib.sha256(sql.encode("utf-8")).hexdigest()[:16], parameters=effective,
                dataAsOf=dt.datetime.now().isoformat(timespec="seconds"), rowCount=len(rows),
                truncated=bool(result.truncated), quality=quality, columns=list(result.columns), rows=rows,
                depth=0, scope=scope, purpose=_text(params.get("purpose"), 200))
        preview = self.budget["previewRows"]
        return dict(
            status=quality, evidenceId=evidence_id, queryIndex=index, queryKey=query["key"],
            sha256=query["sha256"], parameters=effective, columns=list(result.columns),
            outputs=[dict(code=item["code"], label=item["label"], role=item["role"], column=item["column"])
                     for item in query.get("outputs") or [] if item.get("role") in {"指标输出", "返回维度"}],
            rowCount=len(rows), truncated=bool(result.truncated), rows=rows[:preview],
            previewRows=min(len(rows), preview), queryStatus=query.get("status") or "",
            notes=notes + ([f"结果超过 {limit} 行被截断，全量判断须由服务端聚合"] if result.truncated else []),
            budgetUsed=used, budgetLeft=self.budget["maxQueries"] - used)

    # -- drill_relation --------------------------------------------------
    def drill_relation(self, params):
        if not self.allow_queries:
            return dict(status="blocked", message="卡片交接首轮仅确认分析范围，请等待用户选择。")
        if self.scope is None:
            return dict(status="rejected", message="先调用 Ontology-SemanticQuery 确定分析范围。")
        code = _text(params.get("relation_code"), 20)
        relation = self.config["relations"].get(code)
        if not relation:
            return dict(status="rejected", message=f"全局本体中没有关系 {code}")
        if not relation["enabled"]:
            return dict(status="blocked", relation=code, message=f"关系未验收：{relation['disabledReason']}")
        source_evidence = self.evidence.get(_text(params.get("from_evidence"), 12))
        if not self.evidence_in_scope(source_evidence):
            return dict(status="rejected", message="from_evidence 必须是本次分析中已有的证据编号。")
        if source_evidence.get("truncated"):
            return dict(status="rejected", message="请先按所需对象筛选并取得完整证据。")
        depth = int(source_evidence.get("depth") or 0) + 1
        if depth > self.budget["maxEntityHops"]:
            return dict(status="budget_exhausted", message=f"实体下钻深度上限为 {self.budget['maxEntityHops']} 跳。")
        direction = _text(params.get("direction"), 10) or "forward"
        if direction not in {"forward", "reverse"}:
            return dict(status="rejected", message="direction 只能是 forward 或 reverse")
        target_entity = relation["target"] if direction == "forward" else relation["source"]
        source_entity = relation["source"] if direction == "forward" else relation["target"]
        source_column = relation["sourceColumn"] if direction == "forward" else relation["targetColumn"]
        key_column = relation["targetColumn"] if direction == "forward" else relation["sourceColumn"]
        table = _text((self.config["entities"].get(target_entity) or {}).get("table"), 200)
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*\.[A-Za-z_][A-Za-z0-9_]*", table) or not all(
            _ID.fullmatch(column) for column in (source_column, key_column)
        ):
            return dict(status="blocked", relation=code, message="关系缺少合法的物理表或关联字段")
        query_index = source_evidence.get("queryIndex")
        query_entities = self.config["queries"].get(query_index, {}).get("entities", [])
        if source_entity not in query_entities and source_entity != source_evidence.get("entity"):
            return dict(status="rejected", message="证据的登记实体与关系起点不匹配。")
        # Q031 projects the verified business order number instead of a
        # salesorderid. Resolve the keys via the source entity's ordernumber.
        keyed_order = (query_index == "Q031" and source_entity == "LE000025"
                       and source_column == "salesorderid" and "YWLN_D049" in source_evidence["columns"])
        evidence_column = "YWLN_D049" if keyed_order else source_column
        known = {str(row[evidence_column]) for row in source_evidence.get("rows") or []
                 if row.get(evidence_column) is not None}
        keys = [str(item).strip() for item in (params.get("source_keys") or []) if str(item).strip()]
        keys = list(dict.fromkeys(keys))
        if not keys or len(keys) > 200:
            return dict(status="rejected", message="source_keys 需要 1–200 个主键")
        foreign = [key for key in keys if key not in known]
        if foreign:
            return dict(status="rejected", message="source_keys 必须来自 from_evidence 的结果，不能扩到范围外对象。",
                        outside=foreign[:5])
        attributes = self.config["attributes"].get(target_entity) or {}
        fields = [_text(item, 80) for item in (params.get("fields") or [])][:12]
        columns, unknown = [], []
        for field in fields:
            column = _text((attributes.get(field) or {}).get("column"), 80)
            if column and _ID.fullmatch(column):
                columns.append(column)
            else:
                unknown.append(field)
        if unknown or not columns:
            return dict(status="rejected", message="fields 必须是目标逻辑实体的业务属性英文名。", unknown=unknown,
                        entity=target_entity)
        if key_column not in columns:
            columns.insert(0, key_column)
        scope = self.scope_ref()
        with self.lock:
            if self.queries >= self.budget["maxQueries"]:
                return dict(status="budget_exhausted", message="本范围的查询预算已用尽。")
            self.queries += 1
            used = self.queries
        try:
            database = self.database()
            schema = getattr(getattr(database, "config", None), "schema", "ded_public") or "ded_public"
            schema_name, table_name = table.split(".", 1)
            if schema != "ded_public" and _ID.fullmatch(schema):
                schema_name = schema
            select = ", ".join(f'"{column}"' for column in dict.fromkeys(columns))
            if keyed_order:
                # Use the source key as a separate output column so match
                # counts are computed in the same business key as the input.
                order_table = self.config["entities"][source_entity]["table"].split(".")[-1]
                selected = ", ".join(f'target."{column}"' for column in dict.fromkeys(columns))
                match_column = "source_order_number"
                sql = (f'SELECT {selected}, source."ordernumber"::text AS "{match_column}" '
                       f'FROM "{schema_name}"."{table_name}" AS target '
                       f'JOIN "{schema_name}"."{order_table}" AS source '
                       f'ON target."{key_column}"::text = source."{source_column}"::text '
                       'WHERE source."ordernumber"::text = ANY(%(keys)s)')
            else:
                match_column = key_column
                sql = (f'SELECT {select} FROM "{schema_name}"."{table_name}" '
                       f'WHERE "{key_column}"::text = ANY(%(keys)s)')
            with database.snapshot() as reader:
                result = reader.run(sql, dict(keys=keys), max_rows=2000)
        except Exception:  # noqa: BLE001
            return dict(status="error", relation=code, message="储能关系明细查询未完成。", budgetUsed=used)
        rows = [dict(row) for row in result.rows]
        matched = {str(row[match_column]) for row in rows if row.get(match_column) is not None} & set(keys)
        with self.lock:
            evidence_id = self.next_id("E")
            self.evidence[evidence_id] = dict(
                id=evidence_id, kind="relation", relation=code, direction=direction, entity=target_entity,
                fromEvidence=source_evidence["id"], dataAsOf=dt.datetime.now().isoformat(timespec="seconds"),
                rowCount=len(rows), truncated=bool(result.truncated), columns=list(result.columns), rows=rows,
                depth=depth, scope=scope, quality="incomplete" if result.truncated else ("ok" if rows else "empty"))
        preview = self.budget["previewRows"]
        return dict(
            status="incomplete" if result.truncated else ("ok" if rows else "empty"),
            evidenceId=evidence_id, relation=code, name=relation["name"], direction=direction,
            entity=target_entity, cardinality=relation["cardinality"], depth=depth,
            match=dict(sourceKeys=len(keys), matchedKeys=len(matched), unmatchedKeys=len(keys) - len(matched),
                       rows=len(rows), rowsPerMatchedKey=round(len(rows) / len(matched), 2) if matched else 0),
            columns=list(result.columns), rows=rows[:preview],
            notes=["一对多关系：回到上层比较前先按事实键去重或分别聚合，不能直接相乘。"]
            if "N" in relation["cardinality"] else [],
            budgetUsed=used, budgetLeft=self.budget["maxQueries"] - used)

    # -- evaluate_and_record ---------------------------------------------
    def evaluate_and_record(self, params, *, record=True):
        if self.scope is None:
            return dict(status="rejected", message="先调用 Ontology-SemanticQuery 确定分析范围。")
        code = _text(params.get("code"), 40)
        kind = onto.element_kind(self.config, code)
        if kind not in {"risks", "causes"}:
            return dict(status="rejected", message="只能评估全局本体中的风险或根因编码。")
        status = _text(params.get("assessment_status"), 10)
        if status not in STATUSES:
            return dict(status="rejected", message="assessment_status 只能是：" + "、".join(STATUSES))
        support = [_text(item, 12) for item in params.get("evidence_ids") or []]
        counter = [_text(item, 12) for item in params.get("counter_evidence_ids") or []]
        missing_ids = [item for item in support + counter if not self.evidence_in_scope(self.evidence.get(item))]
        if missing_ids:
            return dict(status="rejected", message="引用了本次分析中不存在的证据编号。", unknown=missing_ids)
        missing_inputs = [_text(item, 120) for item in params.get("missing_inputs") or [] if _text(item, 120)]
        basis = _text(params.get("basis"), 600)
        if status in _NEED_EVIDENCE and not support:
            return dict(status="rejected", message=f"“{status}”需要同范围的必要证据：请给出 evidence_ids，否则改用待核实或无法判定。")
        if status in _NEED_EVIDENCE and any(self.evidence[item].get("truncated") or
                                           self.evidence[item].get("quality") in {"incomplete", "missing", "empty"}
                                           for item in support):
            return dict(status="rejected", message="所引证据被截断，不足以判定成立或未命中；请用聚合查询或改为待核实。")
        if status == "无法判定" and not missing_inputs:
            return dict(status="rejected", message="“无法判定”必须在 missing_inputs 中写明缺少的输入、权限、配置或可比口径。")
        if status in _NEED_REASON and not basis:
            return dict(status="rejected", message=f"“{status}”需要在 basis 中写明依据。")
        item = self.config[kind][code]
        if not record:
            return dict(status="validated")
        with self.lock:
            record_id = self.next_id("R")
            record = dict(
                id=record_id, kind=kind[:-1], code=code, name=item.get("name", ""),
                assessmentStatus=status, isEstablished=STATUSES[status], basis=basis,
                evidenceIds=support, counterEvidenceIds=counter, missingInputs=missing_inputs,
                rule=_text(item.get("rule"), 40), decidedBy=_text(params.get("decided_by"), 20) or "规则与证据",
                scope=dict(activity=self.scope["activity"], period=self.scope.get("period")),
                versions=self.versions(), recordedAt=dt.datetime.now().isoformat(timespec="seconds"))
            self.records = [r for r in self.records if not (r["kind"] == record["kind"] and r["code"] == code)]
            self.records.append(record)
        return dict(status="recorded", record={key: value for key, value in record.items() if key != "versions"},
                    note="未评估、不适用均不计为未命中；多根因覆盖同一对象时影响金额按事实主键去重，不能直接相加。")

    def review_assessments(self, narrative, *, record=False):
        """Check explicit risk verdicts before the shared runtime delivers them."""
        issues = []
        for line in narrative.splitlines():
            match = re.match(
                r"^\s*[-*•]?\s*[\x60*\[]*([A-Z][A-Z0-9_-]+)[\x60*\]]*\s*[|｜]\s*"
                r"(成立|未命中|待核实|无法判定|不适用|未评估)\s*[|｜]\s*(.+)", line)
            if not match:
                continue
            code, status, basis = match.groups()
            support, _, counter = basis.partition("反证")
            result = self.evaluate_and_record({
                "code": code, "assessment_status": status, "evidence_ids": re.findall(r"\bE\d+\b", support),
                "counter_evidence_ids": re.findall(r"\bE\d+\b", counter),
                "basis": basis, "missing_inputs": [basis] if status == "无法判定" else [],
            }, record=record)
            if result["status"] == "rejected":
                issues.append(f"{code}：{result['message']}")
        return tuple(issues)
