import {withBasePath} from "./api.js";

export function assistantHome() {
  try {
    const source = new URL(document.referrer);
    if (["http:", "https:"].includes(source.protocol)
      && (source.origin !== location.origin || source.pathname !== location.pathname)) {
      return source.href;
    }
  } catch { /* Direct links may have no referrer. */ }
  return withBasePath("cockpit/overview");
}

export function returnToAssistantSource(event) {
  if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
  if (window.top !== window || window.history.length <= 1) return;
  event.preventDefault();
  window.history.back();
}

const LAST_SESSION = "chuxiaoce.assistant.session";

export function requestedAssistantSession(params, storage) {
  if (params.get("new") === "1") return "";
  const id = params.has("session") ? params.get("session") : storage?.getItem(LAST_SESSION);
  return /^[A-Za-z0-9_-]{1,64}$/.test(id || "") ? id : "";
}

export function rememberAssistantSession(storage, id) {
  if (id) storage?.setItem(LAST_SESSION, id);
  else storage?.removeItem(LAST_SESSION);
}
