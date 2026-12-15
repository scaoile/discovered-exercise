import { spawn } from 'node:child_process';
import { mkdirSync, rmSync, writeFileSync, existsSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { setTimeout as sleep } from 'node:timers/promises';

const proofDir = resolve(process.argv[2]);
const dateDir = join(proofDir, 'output', '2026-11-30');
const edge = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const port = 9333;
const profile = join(proofDir, 'edge-profile');
if (existsSync(profile)) rmSync(profile, { recursive: true, force: true });
mkdirSync(profile, { recursive: true });

const edgeProc = spawn(edge, [
  '--headless=new',
  `--remote-debugging-port=${port}`,
  `--user-data-dir=${profile}`,
  '--no-first-run',
  '--no-default-browser-check',
  '--disable-gpu',
  '--disable-extensions',
  '--window-size=1440,1000',
  'about:blank',
], { stdio: 'ignore' });

async function getJson(path) {
  const res = await fetch(`http://127.0.0.1:${port}${path}`);
  if (!res.ok) throw new Error(`HTTP ${res.status} ${path}`);
  return res.json();
}

let target;
for (let i = 0; i < 80; i++) {
  try {
    const list = await getJson('/json/list');
    target = list.find((t) => t.type === 'page');
    if (target) break;
  } catch {}
  await sleep(250);
}
if (!target) {
  edgeProc.kill();
  throw new Error('Edge DevTools endpoint did not become ready');
}

const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((res, rej) => {
  ws.addEventListener('open', res, { once: true });
  ws.addEventListener('error', rej, { once: true });
});

let nextId = 1;
const pending = new Map();
const listeners = new Map();
const evidence = {
  edgeVersion: null,
  pageUrl: pathToFileURL(join(dateDir, 'index.html')).href,
  events: { console: [], exceptions: [], logEntries: [], dialogs: [], requests: [], loadingFailed: [] },
  pages: {},
};

ws.addEventListener('message', (ev) => {
  const msg = JSON.parse(ev.data);
  if (msg.id) {
    const p = pending.get(msg.id);
    if (p) {
      pending.delete(msg.id);
      if (msg.error) p.reject(new Error(JSON.stringify(msg.error)));
      else p.resolve(msg.result);
    }
    return;
  }
  if (msg.method === 'Runtime.consoleAPICalled') {
    evidence.events.console.push(msg.params);
  } else if (msg.method === 'Runtime.exceptionThrown') {
    evidence.events.exceptions.push(msg.params);
  } else if (msg.method === 'Log.entryAdded') {
    evidence.events.logEntries.push(msg.params.entry);
  } else if (msg.method === 'Page.javascriptDialogOpening') {
    evidence.events.dialogs.push(msg.params);
    send('Page.handleJavaScriptDialog', { accept: false }).catch(() => {});
  } else if (msg.method === 'Network.requestWillBeSent') {
    evidence.events.requests.push({
      url: msg.params.request.url,
      method: msg.params.request.method,
      type: msg.params.type,
    });
  } else if (msg.method === 'Network.loadingFailed') {
    evidence.events.loadingFailed.push(msg.params);
  }
  for (const fn of listeners.get(msg.method) || []) fn(msg.params);
});

function send(method, params = {}) {
  const id = nextId++;
  return new Promise((resolveP, rejectP) => {
    pending.set(id, { resolve: resolveP, reject: rejectP });
    ws.send(JSON.stringify({ id, method, params }));
  });
}

function once(method, timeoutMs = 10000) {
  return new Promise((resolveP, rejectP) => {
    const fn = (params) => {
      clearTimeout(timer);
      const arr = listeners.get(method);
      const idx = arr.indexOf(fn);
      if (idx >= 0) arr.splice(idx, 1);
      resolveP(params);
    };
    const timer = setTimeout(() => {
      const arr = listeners.get(method);
      const idx = arr.indexOf(fn);
      if (idx >= 0) arr.splice(idx, 1);
      rejectP(new Error(`timeout waiting for ${method}`));
    }, timeoutMs);
    if (!listeners.has(method)) listeners.set(method, []);
    listeners.get(method).push(fn);
  });
}

async function evaluate(expression) {
  const res = await send('Runtime.evaluate', {
    expression,
    returnByValue: true,
    awaitPromise: true,
  });
  if (res.exceptionDetails) {
    throw new Error(`evaluate failed: ${JSON.stringify(res.exceptionDetails)}`);
  }
  return res.result.value;
}

async function navigate(url) {
  const loaded = once('Page.loadEventFired');
  const res = await send('Page.navigate', { url });
  if (res.errorText) throw new Error(`navigate failed: ${res.errorText}`);
  await loaded;
  await sleep(300);
}

async function screenshot(name) {
  const metrics = await send('Page.getLayoutMetrics');
  const size = metrics.cssContentSize || metrics.contentSize;
  const width = Math.max(Math.ceil(size.width), 1440);
  const height = Math.max(Math.ceil(size.height), 400);
  await send('Emulation.setDeviceMetricsOverride', {
    width: 1440,
    height: 1000,
    deviceScaleFactor: 1,
    mobile: false,
  });
  const shot = await send('Page.captureScreenshot', {
    format: 'png',
    captureBeyondViewport: true,
    clip: { x: 0, y: 0, width, height, scale: 1 },
  });
  const file = join(proofDir, name);
  writeFileSync(file, Buffer.from(shot.data, 'base64'));
  return { file, width, height };
}

const structureExpr = `(() => {
  const headings = Array.from(document.querySelectorAll('h2')).map(h => h.textContent);
  const anchors = Array.from(document.querySelectorAll('a')).map(a => ({
    text: a.textContent,
    hrefAttr: a.getAttribute('href'),
    resolved: a.href,
    resolvedPathname: decodeURIComponent(new URL(a.href).pathname),
  }));
  const resources = Array.from(document.querySelectorAll('script,link,img,iframe,object,embed,audio,video,source,base')).map(el => el.tagName);
  return {
    url: location.href,
    documentUrl: document.URL,
    title: document.title,
    lang: document.documentElement.lang,
    charset: document.characterSet,
    generatorMeta: document.querySelector('meta[name="generator"]')?.getAttribute('content') ?? null,
    headings,
    anchors,
    resourceElementTags: resources,
    scriptCount: document.querySelectorAll('script').length,
    inlineStyleCount: document.querySelectorAll('[style]').length,
    linkCount: document.links.length,
    bodyText: document.body.innerText,
  };
})()`;

const managerExpr = `(() => {
  const headers = Array.from(document.querySelectorAll('table thead th')).map(th => th.textContent);
  const rows = Array.from(document.querySelectorAll('table tbody tr')).map(tr =>
    Array.from(tr.querySelectorAll('td')).map(td => td.textContent)
  );
  const resources = Array.from(document.querySelectorAll('script,link,img,iframe,object,embed,audio,video,source,base')).map(el => el.tagName);
  return {
    url: location.href,
    title: document.title,
    lang: document.documentElement.lang,
    charset: document.characterSet,
    generatorMeta: document.querySelector('meta[name="generator"]')?.getAttribute('content') ?? null,
    h1: document.querySelector('h1')?.textContent ?? null,
    asOfText: document.body.innerText.match(/As-of Date: [0-9-]+/)?.[0] ?? null,
    headers,
    rows,
    resourceElementTags: resources,
    scriptCount: document.querySelectorAll('script').length,
    anchorCount: document.querySelectorAll('a').length,
    inlineStyleCount: document.querySelectorAll('[style]').length,
    bodyText: document.body.innerText,
  };
})()`;

try {
  await send('Page.enable');
  await send('Runtime.enable');
  await send('Log.enable');
  await send('Network.enable');
  evidence.edgeVersion = (await send('Browser.getVersion')).product;

  const indexUrl = pathToFileURL(join(dateDir, 'index.html')).href;
  await navigate(indexUrl);
  evidence.pages.index = await evaluate(structureExpr);
  evidence.pages.index.screenshot = await screenshot('05-index-screenshot.png');

  // Click the escaped manager link in the rendered page.
  const targetHref = 'r-d-manager-olaf.html';
  const escapedLoaded = once('Page.loadEventFired');
  await evaluate(`document.querySelector('a[href="${targetHref}"]').click()`);
  await escapedLoaded;
  await sleep(300);
  evidence.pages.escapedManager = await evaluate(managerExpr);
  evidence.pages.escapedManager.screenshot = await screenshot('06-r-d-manager-olaf-screenshot.png');

  // Return to the Index, then click the other manager link.
  await navigate(indexUrl);
  const patLoaded = once('Page.loadEventFired');
  await evaluate(`document.querySelector('a[href="pat-manager.html"]').click()`);
  await patLoaded;
  await sleep(300);
  evidence.pages.patManager = await evaluate(managerExpr);
  evidence.pages.patManager.screenshot = await screenshot('07-pat-manager-screenshot.png');

  const missingScoreRow = evidence.pages.patManager.rows.find((r) => r[0].includes('Missing Score'));
  const noDateRow = evidence.pages.patManager.rows.find((r) => r[0].includes('Immediate No Date'));
  const escapedRow = evidence.pages.escapedManager.rows[0];

  evidence.assertions = {
    indexHasNoScriptElements: evidence.pages.index.scriptCount === 0,
    indexHasNoResourceElements: evidence.pages.index.resourceElementTags.length === 0,
    managersHasNoScriptElements:
      evidence.pages.escapedManager.scriptCount === 0 && evidence.pages.patManager.scriptCount === 0,
    managersHaveNoResourceElements:
      evidence.pages.escapedManager.resourceElementTags.length === 0 &&
      evidence.pages.patManager.resourceElementTags.length === 0,
    escapedManagerTitleText:
      evidence.pages.escapedManager.h1 === 'Stuck List: R&D <Manager> "Ölaf"',
    escapedManagerH1Exact: evidence.pages.escapedManager.h1,
    specialCharactersVisibleInManager:
      escapedRow[0] === 'Zoë <script>alert("x")</script> & Co' &&
      escapedRow[2] === 'Plumber & <Main>' &&
      escapedRow[7] === 'Score <80> & "ç"',
    escapedRow,
    managerColumns: evidence.pages.escapedManager.headers,
    managerColumnsMatchContract:
      JSON.stringify(evidence.pages.escapedManager.headers) ===
      JSON.stringify([
        'Candidate', 'Email', 'Job Title', 'Status', 'Stuck Reason',
        'Days Stuck', 'Suggested Next Action', 'Assessment Score',
      ]),
    missingScoreCellBlank: missingScoreRow ? missingScoreRow[7] === '' : false,
    missingScoreRow,
    immediateNoDateDaysUnknown: noDateRow ? noDateRow[5] === 'unknown' : false,
    immediateNoDateRow: noDateRow,
    indexLinksResolved: evidence.pages.index.anchors,
    indexLinksWorkedByClicking:
      evidence.pages.escapedManager.url.endsWith('/r-d-manager-olaf.html') &&
      evidence.pages.patManager.url.endsWith('/pat-manager.html') &&
      evidence.pages.index.anchors.every((a) => a.resolved.startsWith('file:///')),
    noConsoleErrors: evidence.events.exceptions.length === 0 && evidence.events.console.length === 0,
    noDialogs: evidence.events.dialogs.length === 0,
    noFailedRequests: evidence.events.loadingFailed.length === 0,
    requestedUrls: evidence.events.requests.map((r) => r.url),
    onlyFileRequests: evidence.events.requests.every((r) => r.url.startsWith('file:///')),
  };

  writeFileSync(join(proofDir, '04-browser-proof.json'), JSON.stringify(evidence, null, 2), 'utf8');
  console.log(JSON.stringify({ assertions: evidence.assertions, events: evidence.events }, null, 2));
} finally {
  ws.close();
  edgeProc.kill();
  await sleep(500);
  try { rmSync(profile, { recursive: true, force: true }); } catch {}
}
