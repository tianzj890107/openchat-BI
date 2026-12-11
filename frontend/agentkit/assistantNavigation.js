import {withBasePath} from "./api.js";

export const assistantHome = () => withBasePath("cockpit/overview");
export const assistantPage = () => withBasePath("cockpit/assistant");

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
