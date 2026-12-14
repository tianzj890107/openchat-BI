import React from "react";
import {createRoot} from "react-dom/client";

import App from "./App.jsx";
import {installAssistantFetch} from "./assistantFetch.js";
import {AGENTKIT_RUNTIME} from "./messageAdapter.js";
import "./agentkit-theme.css";

const host = document.getElementById("agentkit-root");
if (host && ["assistant", "sessions"].includes(host.dataset.a360)) {
  installAssistantFetch(window);
  host.setAttribute("aria-busy", "false");
  host.dataset.agentkitRuntime = AGENTKIT_RUNTIME;
  createRoot(host).render(
    <App version={host.dataset.appVersion} assistant embedded={host.dataset.a360 === "sessions"} />,
  );
}
