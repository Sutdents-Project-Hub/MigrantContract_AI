// Stage just the client UI. There is no Next server or API proxy in the executable.
import { cpSync, mkdirSync, mkdtempSync, rmSync, readFileSync, writeFileSync } from "node:fs";
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { join } from "node:path";
const root = fileURLToPath(new URL("../../", import.meta.url));
const web = join(root, "web");
const stage = mkdtempSync(join(web, ".portable-"));
const dest = join(root, "build", "ui");
try {
  for (const entry of ["src", "public", "tsconfig.json", "package.json"]) {
    cpSync(join(web, entry), join(stage, entry), {
      recursive: true,
      filter: p => p !== join(web, "src", "app", "api") && p !== join(web, "src", "lib", "backend-proxy.ts"),
    });
  }
  writeFileSync(join(stage, "next.config.mjs"), `
    export default {
      output: "export",
      turbopack: {root: ${JSON.stringify(web)}, rules: {"*.css": {loaders: ["@tailwindcss/turbopack"], as: "*.css"}}}
    };`);
  execFileSync(process.execPath, [join(web, "node_modules/next/dist/bin/next"), "build"], {
    cwd: stage, stdio: "inherit", env: {...process.env, NEXT_TELEMETRY_DISABLED: "1"},
  });
  const out = join(stage, "out");
  const html = readFileSync(join(out, "index.html"), "utf8");
  if (!html.includes("/_next/static/")) throw Error("No static application");
  rmSync(dest, {recursive: true, force: true});
  mkdirSync(dest, {recursive: true});
  cpSync(out, dest, {recursive: true, filter: p => !p.endsWith(".map")});
  writeFileSync(join(dest, "index.html"), html.replace("</body>", '<script src="/heartbeat.js" defer></script></body>'));
  writeFileSync(join(dest, "heartbeat.js"),
    'setInterval(() => fetch("/heartbeat", {cache:"no-store"}).catch(() => {}), 30000);');
} finally {
  rmSync(stage, {recursive:true, force:true});
}

// Include the notices of the shipped frontend alongside the compiled page.
const notices = ["next/license.md", "react/LICENSE", "react-dom/LICENSE", "tailwindcss/LICENSE"];
writeFileSync(join(dest, "frontend-licenses.txt"), notices.map(name =>
  name + "\n" + readFileSync(join(web, "node_modules", name), "utf8")
).join("\n\n"));
