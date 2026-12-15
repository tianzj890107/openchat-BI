// The host opens a dedicated workbench URL. Never reuse an account from another tab.
(() => {
  const values = new URL(location.href).searchParams.getAll("userAccount");
  if (!values.length) return; // A gateway can inject the header instead.
  const account = values.length === 1 && /^[0-9]+$/.test(values[0]) ? values[0] : "";
  const mounted = window.APP_ROOT_PATH || document.querySelector('meta[name="app-root"]')?.content || "";
  const prefix = mounted.replace(/\/+$/, "") + "/api/";
  const original = window.fetch.bind(window);
  window.fetch = function (input, init = {}) {
    const url = new URL(input instanceof Request ? input.url : input, location.href);
    if (url.origin !== location.origin || !url.pathname.startsWith(prefix)) return original(input, init);
    if (!account) return Promise.reject(new Error("userAccount 必须为单个数字账号"));
    const headers = new Headers(init.headers ?? input.headers);
    headers.set("X-User-Account", account);
    return original(input, {...init, headers});
  };
})();
