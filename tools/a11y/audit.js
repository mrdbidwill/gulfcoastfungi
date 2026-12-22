// Run axe-core (WCAG 2.0/2.1/2.2 A, AA and AAA rules, plus best practices) on each page, light and dark.
// It starts its own headless test browser (Chrome for Testing's chrome-headless-shell, pinned in package.json, kept in
// .browsers/) with a throwaway profile, and always closes it and deletes the profile: on success, on error, and on
// Ctrl-C or kill. It never uses /Applications/Google Chrome.app (shared DECISIONS.md, 2026-12-15).
// Usage: node audit.js <base url> <session id or -> <path> [<path> ...]
const CDP = require('chrome-remote-interface');
const { spawn } = require('child_process');
const fs = require('fs');
const os = require('os');
const path = require('path');

const axeSource = fs.readFileSync(require.resolve('axe-core/axe.min.js'), 'utf8');
const [,, base, sessionid, ...paths] = process.argv;
const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'gcf-a11y-'));
let browser = null;
let client = null;

const running = () => browser && browser.exitCode === null && browser.signalCode === null;

// The browser can still be writing to its profile as it dies, so the delete retries briefly.
function cleanup() {
  if (running()) browser.kill('SIGKILL');
  fs.rmSync(profile, { recursive: true, force: true, maxRetries: 10, retryDelay: 100 });
}

// After a run: wait for the browser to be gone before deleting its profile.
async function close() {
  if (running()) {
    const gone = new Promise(r => browser.once('exit', r));
    browser.kill('SIGKILL');
    await gone;
  }
  cleanup();
}
process.on('exit', cleanup);
for (const sig of ['SIGINT', 'SIGTERM', 'SIGHUP']) process.on(sig, () => process.exit(130));

// Backstop for a run killed with no chance to clean up (kill -9): close test browsers left from earlier runs (their
// parent is gone, so they belong to init) and delete their profiles. Only this tool's browser and profiles are touched.
function sweep() {
  const { execFileSync } = require('child_process');
  const prefix = path.join(os.tmpdir(), 'gcf-a11y-');
  for (const line of execFileSync('ps', ['-axo', 'pid=,ppid=,command='], { encoding: 'utf8' }).split('\n')) {
    const m = line.trim().match(/^(\d+)\s+(\d+)\s+(.*)$/);
    if (!m || m[2] !== '1' || !m[3].includes(path.join(__dirname, '.browsers'))) continue;
    const dir = (m[3].match(/--user-data-dir=(\S+)/) || [])[1];
    if (!dir || !dir.startsWith(prefix)) continue;
    try { process.kill(+m[1], 'SIGKILL'); } catch { /* already gone */ }
    fs.rmSync(dir, { recursive: true, force: true });
  }
}

async function launch() {
  sweep();
  const { computeExecutablePath } = await import('@puppeteer/browsers');
  const buildId = require('./package.json').config.chrome;
  const exe = computeExecutablePath({ browser: 'chrome-headless-shell', buildId, cacheDir: path.join(__dirname, '.browsers') });
  if (!fs.existsSync(exe)) throw new Error(`Test browser missing: run "npm run install-browser" in ${__dirname}`);
  // Port 0: the browser picks a free port and writes it to DevToolsActivePort, so no other browser can answer.
  browser = spawn(exe, ['--remote-debugging-port=0', `--user-data-dir=${profile}`, '--no-first-run', 'about:blank'],
    { stdio: 'ignore' });
  const portFile = path.join(profile, 'DevToolsActivePort');
  for (let i = 0; i < 100; i++) {
    if (browser.exitCode !== null) throw new Error('Test browser exited on start');
    if (fs.existsSync(portFile)) {
      const port = +fs.readFileSync(portFile, 'utf8').split('\n')[0];
      if (port) return port;
    }
    await new Promise(r => setTimeout(r, 100));
  }
  throw new Error('Test browser did not start within 10 s');
}

(async () => {
  if (!base || !sessionid || !paths.length) throw new Error('Usage: node audit.js <base url> <session id or -> <path> ...');
  try {
    client = await CDP({ port: await launch() });
    const { Page, Runtime, Network, Emulation } = client;
    await Promise.all([Page.enable(), Runtime.enable(), Network.enable()]);
    if (sessionid !== '-') await Network.setCookie({ name: 'sessionid', value: sessionid, url: base });
    if (process.env.SITE_LANG) await Network.setCookie({ name: 'django_language', value: process.env.SITE_LANG, url: base });  // e.g. SITE_LANG=es
    const results = {};
    for (const scheme of ['light', 'dark']) {
      await Emulation.setEmulatedMedia({ features: [{ name: 'prefers-color-scheme', value: scheme }] });
      for (const p of paths) {
        const loaded = Page.loadEventFired();
        await Page.navigate({ url: base + p });
        await loaded;
        await new Promise(r => setTimeout(r, 300));
        await Runtime.evaluate({ expression: axeSource });
        const { result } = await Runtime.evaluate({ awaitPromise: true, returnByValue: true, expression: `
          axe.run(document, { runOnly: { type: 'tag', values: ['wcag2a','wcag2aa','wcag2aaa','wcag21a','wcag21aa','wcag22aa','best-practice'] } })
            .then(r => ({ url: location.pathname + location.search, violations: r.violations.map(v => ({ id: v.id, impact: v.impact, help: v.help,
               nodes: v.nodes.slice(0, 3).map(n => n.target.join(' ') + ' :: ' + (n.failureSummary || '').split('\\n').slice(1,2).join(' ')) , count: v.nodes.length })) }))` });
        results[scheme + ' ' + p] = result.value;
      }
    }
    console.log(JSON.stringify(results, null, 1));
  } finally {
    if (client) await client.close().catch(() => {});
    await close();
  }
})().catch(e => { console.error(e.message || e); process.exit(1); });
