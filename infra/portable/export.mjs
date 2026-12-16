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
  const serverOnly = new Set(["app/api", "app/login", "proxy.ts", "lib/backend-proxy.ts", "lib/site-access.ts"]
    .map(path => join(web, "src", path)));
  for (const entry of ["src", "public", "tsconfig.json", "package.json"]) {
    cpSync(join(web, entry), join(stage, entry), {
      recursive: true,
      filter: p => !serverOnly.has(p),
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
  cpSync(join(root, "infra", "portable", "heartbeat.js"), join(dest, "heartbeat.js"));
} finally {
  rmSync(stage, {recursive:true, force:true});
}

// Include the notices of the shipped frontend alongside the compiled page.
const notices = ["next/license.md", "react/LICENSE", "react-dom/LICENSE", "tailwindcss/LICENSE"];
const icons = readFileSync(join(web, "src/app/icons.tsx"), "utf8")
  .split(/\r?\n/).filter(line => line.startsWith("// ")).map(line => line.slice(3)).join("\n");
if (!icons.includes("Lucide")) throw Error("Missing icon attribution");
writeFileSync(join(dest, "frontend-licenses.txt"), icons + "\n\n" + notices.map(name =>
  name + "\n" + readFileSync(join(web, "node_modules", name), "utf8")
).join("\n\n"));
