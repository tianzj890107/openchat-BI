import React, {useEffect, useState} from "react";

import {archiveConversation, listConversations} from "./api.js";
import {assistantPage} from "./assistantNavigation.js";
import SessionList from "./components/SessionList.jsx";
import {readPreferences} from "./preferences.js";

export default function AssistantSessions() {
  const [conversations, setConversations] = useState(null);
  const [error, setError] = useState("");
  const [theme] = useState(() => readPreferences().theme);
  const href = assistantPage();
  const target = new URLSearchParams(window.location.search).get("target") === "top" ? "_top" : "_blank";

  useEffect(() => {
    let active = true;
    listConversations().then((items) => {
      if (active) setConversations(items);
    }, (failure) => {
      if (active) setError(`会话列表加载失败：${failure.message}`);
    });
    return () => { active = false; };
  }, []);

  async function archive(id) {
    await archiveConversation(id);
    setConversations((items) => items?.filter((item) => item.id !== id));
  }

  return (
    <aside className="ak-shell ak-assistant-sessions" data-theme={theme} aria-label="储小策会话">
      <header className="ak-brand"><span className="ak-brand-name">储小策会话</span></header>
      <div className="ak-session-pane">
        <SessionList conversations={conversations || []} loading={!conversations && !error} loadError={error} onArchive={archive}
          navigation={{target, newHref: `${href}?new=1`, historyHref: (id) => `${href}?session=${encodeURIComponent(id)}`}} />
      </div>
    </aside>
  );
}
