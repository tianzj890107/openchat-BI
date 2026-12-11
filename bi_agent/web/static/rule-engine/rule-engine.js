/* 规则引擎页面：业务规则只读展示，执行脚本 / 输出模版编辑、试运行、导入导出与 Agent 生成。 */
(function () {
  "use strict";

  const ROOT = (window.APP_ROOT_PATH || "").replace(/\/$/, "");
  const API = `${ROOT}/api/rule-engine`;
  const $ = (id) => document.getElementById(id);
  const STATUS = {
    triggered: ["成立", "bad"], not_triggered: ["不成立", "ok"],
    insufficient: ["数据不足", "warn"], not_applicable: ["不适用", "info"],
  };
  const ORIGIN = { builtin: "内置（迁移自代码）", manual: "人工编写", agent: "Agent 生成", import: "模版导入" };

  const state = {
    ontologies: [], ontology: "", rules: [], code: "", rule: null,
    saved: { script: "", template: "" }, draftApplied: null,
    agentSession: "", agentBusy: false, agentAbort: null, importFile: null,
  };

  // ---------------------------------------------------------------- helpers
  function esc(value) {
    return String(value ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }

  function toast(message, bad) {
    const node = $("toast");
    node.textContent = message;
    node.className = `re-toast show${bad ? " bad" : ""}`;
    clearTimeout(toast.timer);
    toast.timer = setTimeout(() => { node.className = "re-toast"; }, bad ? 5000 : 2500);
  }

  async function request(path, options = {}) {
    const response = await fetch(`${API}${path}`, options);
    let body = null;
    try { body = await response.json(); } catch (_) { body = null; }
    if (!response.ok && response.status !== 422) {
      throw new Error((body && (body.detail || body.message)) || `请求失败：${response.status}`);
    }
    return body;
  }

  function badge(text, kind) {
    return `<span class="re-badge ${kind || ""}">${esc(text)}</span>`;
  }

  function markdown(text) {
    // Minimal rendering: fenced code, inline code, headings, bullets, line breaks.
    const blocks = String(text || "").split(/```/);
    return blocks.map((block, index) => {
      if (index % 2) return `<pre><code>${esc(block.replace(/^[a-z]*\n/, ""))}</code></pre>`;
      return esc(block)
        .replace(/`([^`]+)`/g, "<code>$1</code>")
        .replace(/^### (.*)$/gm, "<strong>$1</strong>")
        .replace(/^## (.*)$/gm, "<h3>$1</h3>")
        .replace(/^# (.*)$/gm, "<h3>$1</h3>")
        .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
        .replace(/^- (.*)$/gm, "• $1")
        .replace(/\n/g, "<br>");
    }).join("");
  }

  function storageGet(key) { try { return localStorage.getItem(key); } catch (_) { return null; } }
  function storageSet(key, value) { try { localStorage.setItem(key, value); } catch (_) { /* optional */ } }

  // ---------------------------------------------------------------- ontologies and rules
  async function loadOntologies() {
    const body = await request("/ontologies");
    state.ontologies = body.ontologies;
    const select = $("ontology");
    select.innerHTML = body.ontologies.map((item) =>
      `<option value="${esc(item.id)}">${esc(item.name)}（已配置 ${item.scripted}/${item.rules}）</option>`).join("");
    const params = new URLSearchParams(location.search);
    const wanted = params.get("ontology") || storageGet("rule-engine.ontology");
    select.value = body.ontologies.some((item) => item.id === wanted) ? wanted : body.ontologies[0].id;
    await selectOntology(select.value, params.get("rule"));
  }

  async function selectOntology(id, code) {
    if (!(await confirmLeave())) {
      $("ontology").value = state.ontology;
      return;
    }
    state.ontology = id;
    storageSet("rule-engine.ontology", id);
    const meta = state.ontologies.find((item) => item.id === id) || {};
    $("runtime").textContent = `使用方：${meta.usedBy || ""}　｜　运行时：${meta.runtime || ""}`;
    $("export").href = `${API}/ontologies/${encodeURIComponent(id)}/template.xlsx`;
    resetAgent();
    await loadRules();
    const first = code && state.rules.some((rule) => rule.code === code) ? code
      : (state.rules.find((rule) => rule.hasScript) || state.rules[0] || {}).code;
    if (first) await selectRule(first, true);
  }

  async function loadRules() {
    const body = await request(`/ontologies/${encodeURIComponent(state.ontology)}/rules`);
    state.rules = body.rules;
    renderRules();
  }

  function renderRules() {
    const query = $("search").value.trim().toLowerCase();
    const onlyScripted = $("only-scripted").checked;
    const shown = state.rules.filter((rule) =>
      (!onlyScripted || rule.hasScript)
      && (!query || `${rule.code} ${rule.name} ${rule.category}`.toLowerCase().includes(query)));
    $("count").textContent = `${shown.length} / ${state.rules.length} 条`;
    $("rules").innerHTML = shown.map((rule) => `
      <li data-code="${esc(rule.code)}" class="${rule.code === state.code ? "active" : ""}">
        <span class="code">${esc(rule.code)}</span>
        <span>${rule.hasScript ? badge(ORIGIN[rule.origin] ? (rule.origin === "builtin" ? "内置脚本" : ORIGIN[rule.origin]) : "已配置", "ok") : badge("未配置")}</span>
        <span class="name">${esc(rule.name)}${rule.category ? ` · ${esc(rule.category)}` : ""}</span>
      </li>`).join("") || `<li class="re-muted">没有匹配的规则</li>`;
  }

  // ---------------------------------------------------------------- rule detail
  function isDirty() {
    const script = $("script");
    const template = $("template");
    return !!script && (script.value !== state.saved.script || template.value !== state.saved.template);
  }

  async function confirmLeave() {
    return !isDirty() || window.confirm("当前规则有未保存的修改，确定离开吗？");
  }

  async function selectRule(code, skipConfirm) {
    if (!skipConfirm && code !== state.code && !(await confirmLeave())) return;
    state.code = code;
    state.draftApplied = null;
    const url = new URL(location.href);
    url.searchParams.set("ontology", state.ontology);
    url.searchParams.set("rule", code);
    history.replaceState(null, "", url);
    renderRules();
    const rule = await request(`/ontologies/${encodeURIComponent(state.ontology)}/rules/${encodeURIComponent(code)}`);
    state.rule = rule;
    state.saved = { script: rule.script, template: rule.template };
    renderDetail();
    $("agent-scope").textContent = `本体 ${state.ontology} · 当前规则 ${code}`;
  }

  function renderDetail() {
    const rule = state.rule;
    const attrs = rule.columns.map((name) =>
      `<tr><th>${esc(name)}</th><td>${esc(rule.attributes[name] || "") || '<span class="re-muted">—</span>'}</td></tr>`).join("");
    const refs = rule.references.length
      ? rule.references.map((item) => badge(`${item.sheet} ${item.code} ${item.name}`, "info")).join("")
      : '<span class="re-muted">本体中没有风险、问题、根因或指标直接引用这条规则</span>';
    const elements = rule.outputElements || [];
    const targets = elements.length
      ? elements.map((item) => `
          <div class="re-target">
            <div class="row">${badge(item.type, "info")}<strong>${esc(item.code)} ${esc(item.name)}</strong></div>
            <div><span class="re-muted">术语规范：</span>${esc(item.terms)}
              <span class="re-muted">（${esc(item.termsSource)}）</span></div>
            ${item.levelRule ? `<div><span class="re-muted">等级规则：</span>${esc(item.levelRule)}</div>` : ""}
            <ul>${item.requirements.map((text) => `<li>${esc(text)}</li>`).join("")}</ul>
          </div>`).join("")
      : '<span class="re-muted">本体中没有风险、问题或根因引用这条规则：它是口径 / 计算类规则，不需要语义输出模版。</span>';
    const origin = rule.origin ? badge(rule.originLabel, rule.origin === "builtin" ? "info" : "ok") : badge("未配置");
    const updated = rule.updatedAt ? `${rule.updatedAt}${rule.updatedBy ? ` · ${rule.updatedBy}` : ""}` : "";
    $("detail").innerHTML = `
      <div class="re-title">
        <span class="code">${esc(rule.code)}</span>
        <h2>${esc(rule.attributes["规则名称"] || "")}</h2>
        ${origin}
        <span class="re-muted">${esc(updated)}</span>
      </div>

      <section class="re-card">
        <header><h2>业务规则属性 <span class="re-lock">只读 · 来自本体</span></h2>
          <span class="re-sub">修改请在本体工作簿中进行后重新生成目录</span></header>
        <table class="re-attrs">${attrs}</table>
      </section>

      <section class="re-card">
        <header><h2>被引用</h2><span class="re-sub">${esc(rule.runtime)}</span></header>
        <div class="re-card-body re-refs">${refs}</div>
      </section>

      <section class="re-card">
        <header><h2>语义输出对象与术语规范</h2>
          <span class="re-sub">输出模版针对下列本体元素，按其术语规范输出一句话结论；模版中可用 {{ elementName }}</span></header>
        <div class="re-card-body">${targets}</div>
      </section>

      <section class="re-card">
        <header>
          <h2>执行脚本与输出模版 <span class="re-badge ok">可编辑</span></h2>
          <span class="re-sub">${rule.migratedFrom ? `内置版本${esc(rule.migratedFrom)}` : ""}</span>
        </header>
        <div class="re-card-body">
          <div class="re-editor-grid">
            <div class="re-editor">
              <label for="script">执行脚本 <small>受限 Python · 定义 judge(ctx)</small></label>
              <textarea id="script" class="re-code" spellcheck="false"></textarea>
            </div>
            <div class="re-editor">
              <label for="template">输出模版 <small>语义输出 · 按术语规范输出一句话 · {{ elementName }}</small></label>
              <textarea id="template" class="re-code light" spellcheck="false"></textarea>
            </div>
          </div>
          <div class="re-problems" id="problems"></div>
          <div class="re-toolbar">
            <button class="re-btn re-primary" id="save" type="button">保存</button>
            <button class="re-btn" id="check" type="button">校验</button>
            <button class="re-btn" id="run" type="button">试运行</button>
            <button class="re-btn" id="history" type="button">修改历史</button>
            ${rule.hasBuiltin ? '<button class="re-btn" id="restore" type="button">恢复内置版本</button>' : ""}
            <input id="note" placeholder="修改说明（可选）" style="flex:1;min-width:160px;padding:6px 8px;border:1px solid var(--line-strong);border-radius:6px">
            <span class="re-dirty" id="dirty"></span>
          </div>
        </div>
      </section>

      <section class="re-card">
        <header><h2>试运行</h2><span class="re-sub">${esc(rule.sampleSource || "没有测试输入：请在左侧填写 ctx JSON")}</span></header>
        <div class="re-card-body re-test-grid">
          <div class="re-editor">
            <label for="ctx">测试输入 ctx <small>JSON</small></label>
            <textarea id="ctx" class="re-code light small" spellcheck="false"></textarea>
          </div>
          <div>
            <label style="font-weight:600;display:block;margin-bottom:6px">运行结果</label>
            <div class="re-result" id="result"><span class="re-muted">点击“试运行”查看 status、level 和模版输出</span></div>
          </div>
        </div>
      </section>`;
    $("script").value = rule.script;
    $("template").value = rule.template;
    $("ctx").value = rule.sample ? JSON.stringify(rule.sample, null, 2) : "{}";
    for (const id of ["script", "template"]) {
      $(id).addEventListener("input", updateDirty);
      $(id).addEventListener("keydown", tabIndent);
    }
    $("save").addEventListener("click", save);
    $("check").addEventListener("click", check);
    $("run").addEventListener("click", run);
    $("history").addEventListener("click", showHistory);
    if (rule.hasBuiltin) $("restore").addEventListener("click", restoreBuiltin);
    updateDirty();
  }

  function tabIndent(event) {
    if (event.key !== "Tab") return;
    event.preventDefault();
    const area = event.target;
    const { selectionStart: start, selectionEnd: end } = area;
    area.setRangeText("    ", start, end, "end");
    updateDirty();
  }

  function updateDirty() {
    $("dirty").textContent = isDirty() ? "有未保存的修改" : "";
  }

  async function check() {
    const body = await request("/check", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ script: $("script").value, template: $("template").value }),
    });
    $("problems").textContent = (body.problems || []).join("\n");
    if (!(body.problems || []).length) toast("语法与安全校验通过");
  }

  async function save() {
    const script = $("script").value;
    const template = $("template").value;
    if (!script.trim() && state.rule.hasBuiltin
        && !window.confirm("执行脚本为空：保存后调用方将无法判定这条规则（显示为数据不足）。确定保存吗？")) return;
    const applied = state.draftApplied;
    const origin = applied && applied.script === script && applied.template === template ? "agent" : "manual";
    const body = await request(`/ontologies/${encodeURIComponent(state.ontology)}/rules/${encodeURIComponent(state.code)}`, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ script, template, origin, note: $("note").value || (origin === "agent" ? "应用 Agent 草稿" : "") }),
    });
    if (!body.ok) {
      $("problems").textContent = (body.problems || []).join("\n");
      toast("保存失败：未通过校验", true);
      return;
    }
    toast((body.warnings || []).length ? `已保存；${body.warnings.join("；")}` : "已保存，下次卡片刷新时生效");
    await loadRules();
    await selectRule(state.code, true);
  }

  async function restoreBuiltin() {
    if (!window.confirm("恢复为内置（迁移自代码）的执行脚本和输出模版？当前内容会保留在修改历史中。")) return;
    await request(`/ontologies/${encodeURIComponent(state.ontology)}/rules/${encodeURIComponent(state.code)}/restore-builtin`, { method: "POST" });
    toast("已恢复内置版本");
    await loadRules();
    await selectRule(state.code, true);
  }

  async function run() {
    let ctx;
    try {
      ctx = JSON.parse($("ctx").value || "{}");
    } catch (error) {
      $("result").innerHTML = `<div class="re-problems">测试输入不是合法 JSON：${esc(error.message)}</div>`;
      return;
    }
    const body = await request(`/ontologies/${encodeURIComponent(state.ontology)}/rules/${encodeURIComponent(state.code)}/test`, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ script: $("script").value, template: $("template").value, ctx }),
    });
    renderResult(body);
  }

  function renderResult(body) {
    if (body.status === "invalid") {
      $("result").innerHTML = `<div class="re-problems">${esc((body.problems || []).join("\n"))}</div>`;
      return;
    }
    if (body.status !== "ok") {
      $("result").innerHTML = `<div class="re-problems">${esc(body.message || body.status)}</div>`;
      return;
    }
    const result = body.result;
    const [label, kind] = STATUS[result.status] || [result.status, ""];
    $("result").innerHTML = `
      <div class="row">${badge(label, kind)}${result.level ? badge(`等级 ${result.level}`, "info") : badge("无等级")}
        ${result.missing.length ? badge(`缺失 ${result.missing.join("、")}`, "warn") : ""}
        <span class="re-muted">输入：${esc(body.inputSource || "")}</span></div>
      <div class="text">${esc(result.text) || '<span class="re-muted">模版输出为空</span>'}</div>
      ${result.element && result.element.code
        ? `<div class="row">${body.semanticOk ? badge("语义输出符合术语规范", "ok") : badge("语义输出不符合术语规范", "warn")}
            <span class="re-muted">输出对象：${esc(result.element.type)} ${esc(result.element.code)} ${esc(result.element.name)}</span></div>`
        : ""}
      ${(body.semanticProblems || []).length ? `<div class="re-problems">${esc(body.semanticProblems.join("；"))}</div>` : ""}
      <pre>${esc(JSON.stringify({ vars: result.vars, codes: result.codes, records: result.records }, null, 2))}</pre>`;
  }

  async function showHistory() {
    const body = await request(`/ontologies/${encodeURIComponent(state.ontology)}/rules/${encodeURIComponent(state.code)}/history`);
    const rows = body.history.map((item, index) => `
      <tr><td>${esc(item.at)}</td><td>${esc(ORIGIN[item.origin] || item.origin)}</td><td>${esc(item.author || "")}</td>
        <td>${esc(item.note || "")}</td><td><button class="re-btn" data-load="${index}">载入到编辑器</button></td></tr>
      <tr><td colspan="5" class="re-history"><details><summary>查看脚本与模版</summary>
        <pre>${esc(item.script)}</pre><pre>${esc(item.template)}</pre></details></td></tr>`).join("");
    $("history-body").innerHTML = body.history.length
      ? `<table class="re-table"><tr><th>时间</th><th>来源</th><th>作者</th><th>说明</th><th></th></tr>${rows}</table>`
      : '<p class="re-muted">还没有保存记录；当前使用的是内置版本或尚未配置。</p>';
    $("history-body").querySelectorAll("[data-load]").forEach((button) => button.addEventListener("click", () => {
      const item = body.history[Number(button.dataset.load)];
      $("script").value = item.script;
      $("template").value = item.template;
      updateDirty();
      $("history-dialog").close();
      toast("已载入到编辑器，保存后生效");
    }));
    $("history-dialog").showModal();
  }

  // ---------------------------------------------------------------- import / export
  async function previewImport(file) {
    state.importFile = file;
    const form = new FormData();
    form.append("file", file);
    let body;
    try {
      body = await request(`/ontologies/${encodeURIComponent(state.ontology)}/import?dry_run=true`, { method: "POST", body: form });
    } catch (error) {
      toast(error.message, true);
      return;
    }
    const changed = body.apply.filter((item) => !item.unchanged);
    const list = (items, kind) => items.map((item) =>
      `<tr><td>${esc(item.row)}</td><td>${esc(item.code)}</td><td>${badge(kind[0], kind[1])}</td><td>${esc(item.message || item.name || "")}</td></tr>`).join("");
    $("import-body").innerHTML = `
      <p>文件：${esc(file.name)}　→　本体 <strong>${esc(state.ontology)}</strong></p>
      <p>将更新 <strong>${changed.length}</strong> 条规则的执行脚本 / 输出模版；内容相同 ${body.apply.length - changed.length} 条；
         跳过 ${body.skipped.length} 条；错误 ${body.errors.length} 条（错误行不会导入）。本体属性列只读，不会被修改。</p>
      <table class="re-table"><tr><th>行</th><th>规则</th><th>结果</th><th>说明</th></tr>
        ${list(changed, ["将更新", "ok"])}${list(body.errors, ["错误", "bad"])}${list(body.warnings, ["提示", "warn"])}${list(body.skipped, ["跳过", ""])}
      </table>`;
    $("import-apply").disabled = !changed.length;
    $("import-dialog").showModal();
  }

  async function applyImport() {
    const form = new FormData();
    form.append("file", state.importFile);
    try {
      const body = await request(`/ontologies/${encodeURIComponent(state.ontology)}/import`, { method: "POST", body: form });
      toast(`已导入 ${body.saved.length} 条规则`);
    } catch (error) {
      toast(error.message, true);
      return;
    }
    $("import-dialog").close();
    await loadRules();
    if (state.code) await selectRule(state.code, true);
  }

  // ---------------------------------------------------------------- agent
  function newSessionId() {
    return `rule-engine-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`;
  }

  function resetAgent() {
    if (state.agentAbort) state.agentAbort.abort();
    state.agentSession = newSessionId();
    $("agent-log").innerHTML = `<div class="re-msg tool">新对话：Agent 以本体 ${esc(state.ontology)} 的全部页面为上下文；草稿需要你确认后才会应用和保存。</div>`;
    $("drafts").innerHTML = "";
  }

  function appendMessage(kind, html) {
    const node = document.createElement("div");
    node.className = `re-msg ${kind}`;
    node.innerHTML = html;
    $("agent-log").appendChild(node);
    $("agent-log").scrollTop = $("agent-log").scrollHeight;
    return node;
  }

  const TOOL_LABEL = {
    RuleGet: "读取规则与测试输入", RuleOntologySheet: "读取本体页", RuleTest: "测试脚本", RuleSubmitDraft: "提交草稿",
  };

  async function sendAgent(text) {
    if (state.agentBusy || !text.trim()) return;
    if (!state.code) { toast("请先选择一条规则", true); return; }
    state.agentBusy = true;
    $("agent-send").disabled = true;
    $("agent-status").textContent = "Agent 正在处理…";
    appendMessage("user", esc(text));
    let answer = null;
    let raw = "";
    const controller = new AbortController();
    state.agentAbort = controller;
    try {
      const response = await fetch(`${API}/chat`, {
        method: "POST", headers: { "Content-Type": "application/json" }, signal: controller.signal,
        body: JSON.stringify({ message: text, session_id: state.agentSession, ontology: state.ontology, rule: state.code }),
      });
      if (!response.ok || !response.body) {
        let detail = "";
        try { const body = await response.json(); detail = body.detail?.message || body.detail || body.message || ""; } catch (_) { /* */ }
        throw new Error(detail || `请求失败：${response.status}`);
      }
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      for (;;) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const parts = buffer.split("\n\n");
        buffer = parts.pop();
        for (const part of parts) {
          const line = part.split("\n").find((item) => item.startsWith("data: "));
          if (!line) continue;
          let event;
          try { event = JSON.parse(line.slice(6)); } catch (_) { continue; }
          if (event.type === "text_delta" || event.type === "text") {
            if (!answer) answer = appendMessage("assistant", "");
            raw += event.text || "";
            answer.innerHTML = markdown(raw);
          } else if (event.type === "tool_start") {
            answer = null; raw = "";
            appendMessage("tool", `→ ${esc(TOOL_LABEL[event.name] || event.name)}`);
          } else if (event.type === "error") {
            appendMessage("error", esc(event.message || "Agent 出错"));
          } else if (event.type === "answer_blocked" && event.message) {
            appendMessage("tool", esc(event.message));
          }
          $("agent-log").scrollTop = $("agent-log").scrollHeight;
        }
      }
    } catch (error) {
      if (error.name !== "AbortError") appendMessage("error", esc(error.message));
    } finally {
      state.agentBusy = false;
      state.agentAbort = null;
      $("agent-send").disabled = false;
      $("agent-status").textContent = "";
      await loadDrafts();
    }
  }

  async function loadDrafts() {
    const body = await request(`/chat/${encodeURIComponent(state.agentSession)}/drafts`);
    const drafts = (body.drafts || []).slice().reverse();
    state.drafts = drafts;
    $("drafts").innerHTML = drafts.map((draft, index) => {
      const test = draft.test || {};
      const result = test.result || {};
      const [label, kind] = test.status === "ok" ? (STATUS[result.status] || [result.status, ""]) : ["测试未通过", "bad"];
      return `<div class="re-draft">
        <header><strong>草稿 ${esc(draft.id)} · ${esc(draft.code)}</strong>${badge(`测试：${label}`, kind)}</header>
        <p>${esc(draft.explanation)}</p>
        <button class="re-btn re-primary" data-apply="${index}" type="button">应用到编辑器</button>
        ${draft.code !== state.code ? `<span class="re-muted">（属于规则 ${esc(draft.code)}，应用时会切换）</span>` : ""}
      </div>`;
    }).join("");
    $("drafts").querySelectorAll("[data-apply]").forEach((button) => button.addEventListener("click", async () => {
      const draft = state.drafts[Number(button.dataset.apply)];
      if (draft.code !== state.code) await selectRule(draft.code);
      if (draft.code !== state.code) return;
      $("script").value = draft.script;
      $("template").value = draft.template;
      state.draftApplied = { script: draft.script, template: draft.template };
      updateDirty();
      toast("草稿已应用到编辑器：试运行确认后点击“保存”");
    }));
  }

  // ---------------------------------------------------------------- wiring
  async function showHelp() {
    const body = await request("/contract");
    $("help-body").innerHTML = markdown(body.markdown);
    $("help").showModal();
  }

  function bind() {
    $("ontology").addEventListener("change", (event) => selectOntology(event.target.value));
    $("search").addEventListener("input", renderRules);
    $("only-scripted").addEventListener("change", renderRules);
    $("rules").addEventListener("click", (event) => {
      const item = event.target.closest("li[data-code]");
      if (item) selectRule(item.dataset.code);
    });
    $("import-file").addEventListener("change", (event) => {
      const file = event.target.files[0];
      event.target.value = "";
      if (file) previewImport(file);
    });
    $("import-apply").addEventListener("click", applyImport);
    $("toggle-help").addEventListener("click", showHelp);
    $("toggle-agent").addEventListener("click", () => {
      $("agent").hidden = !$("agent").hidden;
      storageSet("rule-engine.agent", $("agent").hidden ? "0" : "1");
    });
    $("agent-new").addEventListener("click", resetAgent);
    $("agent-form").addEventListener("submit", (event) => {
      event.preventDefault();
      const text = $("agent-input").value;
      $("agent-input").value = "";
      sendAgent(text);
    });
    $("agent-input").addEventListener("keydown", (event) => {
      if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
        event.preventDefault();
        $("agent-form").requestSubmit();
      }
    });
    document.querySelectorAll(".re-quick [data-prompt]").forEach((button) =>
      button.addEventListener("click", () => sendAgent(button.dataset.prompt)));
    document.querySelectorAll("[data-close]").forEach((button) =>
      button.addEventListener("click", () => button.closest("dialog").close()));
    window.addEventListener("beforeunload", (event) => {
      if (isDirty()) { event.preventDefault(); event.returnValue = ""; }
    });
    if (storageGet("rule-engine.agent") === "1") $("agent").hidden = false;
  }

  bind();
  loadOntologies().catch((error) => {
    $("detail").innerHTML = `<div class="re-problems">规则引擎加载失败：${esc(error.message)}</div>`;
  });
})();
