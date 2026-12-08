// Development-only parser, unrelated to the desktop application's technology stack.
import { readFile, readdir, writeFile } from 'node:fs/promises';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { dirname, resolve } from 'node:path';
import { createRequire } from 'node:module';
const here = dirname(fileURLToPath(import.meta.url));
const require = createRequire(resolve(here, 'mermaid-validator/package.json'));
const { JSDOM } = require('jsdom');
const dom = new JSDOM('<!doctype html><html><body></body></html>');
globalThis.window = dom.window;
globalThis.document = dom.window.document;
const { default: mermaid } = await import(pathToFileURL(require.resolve('mermaid')).href);
mermaid.initialize({ startOnLoad: false, securityLevel: 'strict' });
const dir = resolve(here, '../docs/gd5/diagrams');
const results = [];
for (const name of (await readdir(dir)).filter(n => n.endsWith('.mmd')).sort()) {
  try {
    await mermaid.parse(await readFile(resolve(dir, name), 'utf8'));
    results.push({ file: name, status: 'Passed' });
  } catch (error) {
    results.push({ file: name, status: 'Failed', error: String(error) });
  }
}
await writeFile(resolve(here, '../docs/gd5/diagrams/parse_results.json'), JSON.stringify({ parser: 'mermaid', version: require('mermaid/package.json').version, results }, null, 2) + '\n');
console.log(JSON.stringify(results, null, 2));
if (results.some(r => r.status === 'Failed')) process.exitCode = 1;


