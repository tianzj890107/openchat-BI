import React from "react";
import {createRoot} from "react-dom/client";

import App from "./App.jsx";
import {installAssistantFetch} from "./assistantFetch.js";
import {AGENTKIT_RUNTIME} from "./messageAdapter.js";
import "./agentkit-theme.css";

function containEmbeddedConversation(host) {
  document.documentElement.classList.add("ak-embedded-page");
  if (window.top === window || typeof IntersectionObserver !== "function") return;

  // A host can stretch the iframe to the full dashboard height. Measure the
  // part of the frame visible on screen without reading the parent document.
  const probe = document.createElement("div");
  probe.setAttribute("aria-hidden", "true");
  probe.className = "ak-embed-scroll-probe";
  host.after(probe);

  const observer = new IntersectionObserver((entries) => {
    const viewport = entries.find(({target}) => target === host);
    if (!viewport) {
      // The visible percentage can stay constant as the outer page scrolls.
      // When the previous visible strip is clipped, sample the frame again.
      if (entries.some(({intersectionRatio}) => intersectionRatio < 1)) {
        observer.unobserve(host);
        observer.observe(host);
      }
      return;
    }
    const {intersectionRect: visible, boundingClientRect: frame} = viewport;
    const top = Math.ceil(visible.top - frame.top);
    const bottom = Math.floor(visible.bottom - frame.top);
    if (!viewport.isIntersecting || bottom <= top) {
      observer.unobserve(probe);
      return;
    }
    host.style.setProperty("--ak-embed-top", `${top}px`);
    host.style.setProperty("--ak-embed-height", `${bottom - top}px`);
    probe.style.left = `${visible.left - frame.left + visible.width / 2}px`;
    probe.style.top = `${top}px`;
    probe.style.height = `${bottom - top}px`;
    observer.observe(probe);
  }, {threshold: Array.from({length: 101}, (_, index) => index / 100)});
  observer.observe(host);
}

const host = document.getElementById("agentkit-root");
if (host && ["assistant", "sessions"].includes(host.dataset.a360)) {
  const embedded = host.dataset.a360 === "sessions";
  if (embedded) containEmbeddedConversation(host);
  installAssistantFetch(window);
  host.setAttribute("aria-busy", "false");
  host.dataset.agentkitRuntime = AGENTKIT_RUNTIME;
  createRoot(host).render(
    <App version={host.dataset.appVersion} assistant embedded={embedded} />,
  );
}
