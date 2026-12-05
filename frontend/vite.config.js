import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";
import { adsenseVerification } from "./src/catalogAdConfig.mjs";

function adsenseOwnership(env) {
  const ownership = adsenseVerification(env);
  const serveAdsTxt = server => {
    if (!ownership) return;
    server.middlewares.use((request, response, next) => {
      if (!["GET", "HEAD"].includes(request.method) || request.url.split("?")[0] !== "/ads.txt") return next();
      response.setHeader("Content-Type", "text/plain; charset=utf-8");
      response.end(request.method === "HEAD" ? undefined : ownership.adsTxt);
    });
  };
  return {
    name: "souqsmart-adsense-ownership",
    transformIndexHtml() {
      if (!ownership) return [];
      return [{ tag: "meta", attrs: { name: "google-adsense-account", content: ownership.client }, injectTo: "head" }];
    },
    generateBundle() {
      if (ownership) this.emitFile({ type: "asset", fileName: "ads.txt", source: ownership.adsTxt });
    },
    configureServer: serveAdsTxt,
    configurePreviewServer: serveAdsTxt,
  };
}

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "");
  const proxy = { "/api/v1": {
    target: env.SOUQSMART_DEV_API || "http://127.0.0.1:8000",
    changeOrigin: true,
  } };
  return { plugins: [react(), adsenseOwnership(env)], server: { proxy }, preview: { proxy } };
});
