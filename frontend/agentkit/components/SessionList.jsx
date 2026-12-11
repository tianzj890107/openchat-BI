import React, {useEffect, useId, useRef, useState} from "react";
import {Archive} from "lucide-react";

function ArchiveDialog({title, pending, error, onCancel, onConfirm}) {
  const dialog = useRef(null);
  const heading = useId();
  useEffect(() => {
    const element = dialog.current;
    if (typeof element.showModal === "function") element.showModal();
    else element.setAttribute("open", "");
    return () => element.close?.();
  }, []);

  return (
    <dialog className="ak-settings ak-session-archive-dialog" ref={dialog} aria-labelledby={heading}
      onCancel={(event) => { event.preventDefault(); if (!pending) onCancel(); }}>
      <header className="ak-settings-head"><h2 id={heading}>归档「{title}」？</h2></header>
      <p>归档后，这条会话将从列表移除。原有对话和分析结果会保留。</p>
      {error ? <p role="alert">{error}</p> : null}
      <div className="ak-archive-actions">
        <button type="button" className="ak-ghost" disabled={pending} onClick={onCancel}>取消</button>
        <button type="button" className="ak-primary" disabled={pending} onClick={onConfirm}>
          {pending ? "正在归档…" : "确认归档"}
        </button>
      </div>
    </dialog>
  );
}

function SessionAction({href, target, onClick, disabled, ...props}) {
  if (href) return <a href={href} target={target} rel="noopener" {...props} />;
  return <button type="button" disabled={disabled} onClick={onClick} {...props} />;
}

export default function SessionList({conversations, activeId, onNew, onSelect, onArchive, busy, navigation, loading, loadError}) {
  const [query, setQuery] = useState("");
  const [target, setTarget] = useState(null);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const search = query.trim().toLowerCase();
  const visible = conversations.filter((item) => [item.title, item.preview, item.first_user_question]
    .some((value) => String(value || "").toLowerCase().includes(search)));

  async function confirmArchive() {
    if (pending) return;
    setPending(true);
    setError("");
    try {
      await onArchive(target.id);
      setTarget(null);
    } catch (failure) {
      setError(failure.message);
    } finally {
      setPending(false);
    }
  }

  return (
    <div className="ak-sessions-inner">
      <SessionAction className="ak-new" onClick={onNew} disabled={busy} href={navigation?.newHref} target={navigation?.target}>新建会话</SessionAction>
      <input type="search" className="ak-session-search" value={query}
        onChange={(event) => setQuery(event.target.value)} placeholder="搜索会话" aria-label="搜索会话" />
      {loadError ? <p className="ak-notice" role="alert">{loadError}</p> : loading ? (
        <p className="ak-sessions-empty" role="status">正在加载会话…</p>
      ) : visible.length === 0 ? (
        <p className="ak-sessions-empty">{search ? "没有匹配的会话" : "还没有历史会话。新建一个并开始提问。"}</p>
      ) : (
        <ul className="ak-session-items">
          {visible.map((item) => {
            const id = String(item.id ?? item.cid ?? "");
            const title = item.title || item.preview || "未命名会话";
            return (
              <li key={id} className="ak-session-row">
                <SessionAction className="ak-session" data-active={id === activeId ? "1" : undefined}
                  disabled={busy} onClick={() => onSelect(id)} title={title}
                  href={navigation?.historyHref(id)} target={navigation?.target}>
                  <span className="ak-session-title">{title}</span>
                  {item.updated_at || item.created_at ? <span className="ak-session-time">{String(item.updated_at || item.created_at).slice(0, 16)}</span> : null}
                </SessionAction>
                <button type="button" className="ak-ghost ak-session-archive" title="归档会话" aria-label="归档会话"
                  disabled={busy || !id} onClick={() => { setError(""); setTarget({id, title}); }}>
                  <Archive size={16} aria-hidden="true" />
                </button>
              </li>
            );
          })}
        </ul>
      )}
      {target ? <ArchiveDialog title={target.title} pending={pending} error={error}
        onCancel={() => setTarget(null)} onConfirm={confirmArchive} /> : null}
    </div>
  );
}
