import React, {useId, useLayoutEffect, useRef, useState} from "react";

import MarkdownText from "../adapters/MarkdownText.jsx";
import ToolGroup, {ActivityLabel, ToolGroupTrigger} from "../adapters/ToolGroup.jsx";
import SopBar, {buildSopView, SopBarTrigger} from "./SopBar.jsx";

function Clarification({choice, onChoose, onStop}) {
  const [selected, setSelected] = useState(() => (choice.picked || []).map((item) => item.id));
  const [manual, setManual] = useState(() => (choice.picked || []).find((item) => item.id.startsWith("manual:"))?.label || "");
  const options = choice.options || [];
  const toggle = (option) => {
    const id = String(option.id ?? option.label ?? "");
    setSelected((current) =>
      current.includes(id) ? current.filter((item) => item !== id) : [...current, id],
    );
  };
  const submit = (event) => {
    event.preventDefault();
    const picked = options.filter((option) => selected.includes(String(option.id ?? option.label ?? "")));
    if (manual.trim()) picked.push({id: `manual:${manual.trim()}`, label: manual.trim()});
    if (picked.length) onChoose(picked);
  };
  return (
    <form className="ak-clarify" aria-label="补充条件" onSubmit={submit}>
      <p className="ak-clarify-question">{choice.question}</p>
      {choice.context ? <MarkdownText text={choice.context} /> : null}
      {choice.error ? <p role="alert">{choice.error}</p> : null}
      <ul className="ak-clarify-options">
        {options.map((option) => {
          const id = String(option.id ?? option.label ?? "");
          const label = option.label ?? option.title ?? id;
          return (
            <li key={id}>
              <label className="ak-option">
                <input
                  type="checkbox"
                  checked={selected.includes(id)}
                  onChange={() => toggle(option)}
                />
                <span className="ak-option-label">{label}</span>
                {option.detail ? <span className="ak-option-detail">{option.detail}</span> : null}
              </label>
            </li>
          );
        })}
      </ul>
      <div className="ak-clarify-actions">
        <input aria-label="自定义补充条件" placeholder="输入其他条件" value={manual} onChange={(event) => setManual(event.target.value)} />
        <button type="submit" className="ak-primary" disabled={!selected.length && !manual.trim()}>
          {selected.length ? `确定（已选 ${selected.length} 项）` : "确定"}
        </button>
        <button type="button" className="ak-ghost" onClick={onStop}>结束本轮</button>
      </div>
    </form>
  );
}

function TurnActivity({turn, hitCount, onOpenHits, onOpenOntology}) {
  const id = useId();
  const frame = useRef(null);
  const header = useRef(null);
  const [sopOpen, setSopOpen] = useState(false);
  const [toolsOverride, setToolsOverride] = useState(null);
  const active = turn.status === "streaming" || turn.status === "paused";
  const {tools, thinking} = turn.assistant;
  const toolsOpen = toolsOverride?.active === active ? toolsOverride.open : active && tools.length > 0;
  const running = active && tools.some((tool) => tool.status === "running");
  const sopView = buildSopView(turn.sop, turn.status);
  const toggleTools = () => {
    if (toolsOpen && header.current.getBoundingClientRect().top > frame.current.getBoundingClientRect().top + 1) {
      frame.current.scrollIntoView({block: "start"});
    }
    setToolsOverride({active, open: !toolsOpen});
  };

  return (
    <section className="ak-turn-activity" ref={frame}>
      <div className="ak-activity-header" ref={header}>
        <SopBarTrigger view={sopView} status={turn.status} open={sopOpen} id={`${id}-sop`} onClick={() => setSopOpen(!sopOpen)} />
        <div data-agentkit-hits>
          <button type="button" className="ak-tools ak-tools-trigger" aria-haspopup="dialog" onClick={onOpenHits}>
            <ActivityLabel>命中本体 <span className="ak-activity-count">命中 {hitCount} 个本体</span></ActivityLabel>
          </button>
        </div>
        <ToolGroupTrigger count={tools.length} active={running} open={toolsOpen} controls={`${id}-tools`} onClick={toggleTools} />
      </div>
      <SopBar view={sopView} open={sopOpen} id={`${id}-sop`} />
      {active && thinking?.trim() ? (
        <details className="ak-thinking"><summary>思考过程</summary><p>{thinking}</p></details>
      ) : null}
      <ToolGroup open={toolsOpen} id={`${id}-tools`} tools={tools} onOpenOntology={onOpenOntology} />
    </section>
  );
}

function Turn({turn, error, onRetry, onOpenOntology, hitCount, onOpenHits}) {
  const {text} = turn.assistant;
  const hasAnswer = Boolean(text.trim());
  const showError = turn.status === "error";
  return (
    <article className="ak-turn">
      {turn.user ? <div className="ak-user" tabIndex={-1} data-question-anchor={turn.id}>
        {turn.attachments?.length ? <p className="ak-turn-attachments">{turn.attachments.join(" · ")}</p> : null}
        <p>{turn.user}</p>
      </div> : null}
      {(turn.resolvedChoices || []).map((choice, index) => (
        <p key={index} className="ak-choice-confirmed">已确认：{choice.labels.join("、")}</p>
      ))}
      {(turn.warnings || []).map((warning, index) => <p key={index} className="ak-progress ak-progress--warn">{warning}</p>)}
      <div className="ak-assistant">
        <TurnActivity turn={turn} hitCount={hitCount} onOpenHits={onOpenHits} onOpenOntology={onOpenOntology} />
        {hasAnswer ? <MarkdownText text={text} /> : null}
        {showError ? (
          <div className="ak-inline-error" role="alert">
            <span>{error || "本轮分析失败"}</span>
            <button type="button" className="ak-link" onClick={onRetry}>重试本轮</button>
          </div>
        ) : null}
      </div>
    </article>
  );
}

export default function Thread({turns, status, error, pendingChoice, onChoose, onStop, onRetry, onOpenOntology,
  hitCount, onOpenHits, jump, onPrefill, mode, name, welcome}) {
  const transcriptRef = useRef(null);
  const followLatest = useRef(true);
  useLayoutEffect(() => {
    const viewport = transcriptRef.current;
    if (viewport && followLatest.current) viewport.scrollTop = viewport.scrollHeight;
  }, [turns, status, pendingChoice]);
  useLayoutEffect(() => {
    if (!jump) return;
    const target = [...(transcriptRef.current?.querySelectorAll("[data-question-anchor]") || [])]
      .find((node) => node.dataset.questionAnchor === jump.id);
    if (!target) return;
    followLatest.current = false;
    target.focus({preventScroll: true});
    target.scrollIntoView?.({block: "start"});
  }, [jump]);

  const trackScroll = ({currentTarget}) => {
    followLatest.current = currentTarget.scrollHeight - currentTarget.scrollTop - currentTarget.clientHeight < 48;
  };

  if (!turns.length) {
    return (
      <div className="ak-transcript" ref={transcriptRef} onScroll={trackScroll}>
        <div className="ak-empty" role="status">
          {welcome || <>
            <h2 className="ak-empty-title">{name ? `${name}，你好。 ` : ""}从一个经营问题开始</h2>
          <p className="ak-empty-text">
            展开工具调用可查看查询证据和本体命中。生成的明细和图表会出现在结果看板。
          </p>
          <ul className="ak-suggestions">
            {(mode === "report" ? ["概括报表中的主要变化和异常。", "按业务板块对比本期和上期的变化。"] : [
              "PACK 未签单商机主要涉及哪些客户和产品部？缺口怎么算出来的？",
              "本期商机覆盖风险最高的三个客户是谁，依据是什么？",
            ]).map((prompt) => <li key={prompt}><button type="button" className="ak-ghost"
              onClick={() => onPrefill(prompt)}>{prompt}</button></li>)}
          </ul>
          </>}
        </div>
      </div>
    );
  }

  return (
    <div className="ak-transcript" ref={transcriptRef} onScroll={trackScroll} aria-live="polite">
      {turns.map((turn) => (
        <Turn key={turn.id} turn={turn} error={error} onRetry={onRetry} onOpenOntology={onOpenOntology}
          hitCount={hitCount} onOpenHits={onOpenHits} />
      ))}

      {pendingChoice ? <Clarification key={pendingChoice.toolUseId || pendingChoice.question} choice={pendingChoice}
        onChoose={onChoose} onStop={onStop} /> : null}

      {status === "interrupted" ? (
        <div className="ak-progress ak-progress--warn" role="status">
          本轮已停止，已保留当前结论与结果；可继续追问。
        </div>
      ) : null}
    </div>
  );
}
