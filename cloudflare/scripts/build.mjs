// Prepara os arquivos que o Worker precisa, a partir das pastas originais do app:
//   ../templates/*.html  ->  src/templates.generated.js (texto embutido no código)
//   ../static/**         ->  public/static/** (servidos direto pela Cloudflare)
// Roda sozinho antes de "wrangler dev" / "wrangler deploy" (build.command).

import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, "..");
const repo = path.resolve(root, "..");

const templatesDir = path.join(repo, "templates");
const sources = {};
for (const name of fs.readdirSync(templatesDir).sort()) {
  if (name.endsWith(".html")) sources[name] = fs.readFileSync(path.join(templatesDir, name), "utf8");
}
const out =
  "// ARQUIVO GERADO por scripts/build.mjs a partir de ../templates. Não edite à mão.\n" +
  `export default ${JSON.stringify(sources, null, 0)};\n`;
fs.writeFileSync(path.join(root, "src", "templates.generated.js"), out);

const staticSrc = path.join(repo, "static");
const staticDst = path.join(root, "public", "static");
fs.rmSync(path.join(root, "public"), { recursive: true, force: true });
fs.cpSync(staticSrc, staticDst, { recursive: true });

console.log(`build: ${Object.keys(sources).length} templates, static copiado para public/static`);
