import {defineConfig} from "vite";
import react from "@vitejs/plugin-react";
import {resolve} from "node:path";
import {fileURLToPath} from "node:url";

const here = fileURLToPath(new URL(".", import.meta.url));

// 储小策助手：复用完整 AgentKit 工作台，单独构建，避免覆盖 /workbench-agentkit 产物。
export default defineConfig({
  plugins: [react()],
  publicDir: false,
  define: {"process.env.NODE_ENV": JSON.stringify("production")},
  build: {
    outDir: resolve(here, "../bi_agent/web/static/vendor/agentkit"),
    emptyOutDir: false,
    lib: {
      entry: resolve(here, "agentkit/assistant-main.jsx"),
      formats: ["iife"],
      name: "ChuxiaoceAssistant",
      fileName: () => "workbench-assistant.js",
      cssFileName: "workbench-assistant",
    },
  },
});
