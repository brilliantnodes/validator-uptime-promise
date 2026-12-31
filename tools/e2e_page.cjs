// Drives the page like a visitor. usage: node e2e_page.cjs <url> <folder for screenshots> look|day|promise|wallet (needs playwright)
const { chromium } = require(process.env.PLAYWRIGHT || "playwright");
(async () => {
  const [url, dir, part] = process.argv.slice(2);
  const proxy = process.env.https_proxy || process.env.HTTPS_PROXY;
  const b = await chromium.launch({ ...(proxy ? { proxy: { server: proxy, bypass: "localhost,127.0.0.1" } } : {}) });
  const p = await (await b.newContext({ viewport: { width: 1200, height: 900 }, ignoreHTTPSErrors: false })).newPage();
  p.on("console", (m) => { if (m.type() === "error") console.log("console error:", m.text().slice(0, 200)); });
  p.on("pageerror", (e) => console.log("page error:", String(e).slice(0, 300)));
  const text = (s) => p.locator(s).innerText();
  const done = async (name) => {
    await p.waitForFunction(() => { const n = document.querySelector("#life-note").textContent; return !document.querySelector("#form-error").hidden || /refused|did not|Nothing|not confirm|Not finished/.test(n) || document.querySelector("#result").textContent; }, null, { timeout: 240000 });
    console.log(`\n[${name}] ${await text("#life-note")} ${await text("#life-votes")} ${await text("#form-error")}\n${(await text("#result")).slice(0, 900)}`);
  };
  const account = async () => { await p.click("#btn-acct"); await p.waitForFunction(() => /ready/.test(document.querySelector("#btn-acct").textContent) || !document.querySelector("#acct-error").hidden, null, { timeout: 60000 }); console.log(await text("#acct-error")); };
  if (part === "wallet") {
    // A stand-in for MetaMask: the same questions and answers, signed by a fresh key made here.
    const { createAccount, generatePrivateKey } = await import(process.env.GENLAYER || "genlayer-js");
    const a = createAccount(generatePrivateKey()); let id = 1;
    await p.exposeFunction("walletAsk", async (method, params) => {
      if (method === "eth_requestAccounts" || method === "eth_accounts") return [a.address];
      if (method === "eth_chainId") return globalThis.on ? "0xf22f" : "0x1";
      if (method === "wallet_addEthereumChain") { console.log("wallet asked to add", JSON.stringify(params[0])); return null; }
      if (method === "wallet_switchEthereumChain") { globalThis.on = true; return null; }
      if (method !== "eth_sendTransaction") throw new Error("unexpected " + method);
      const t = params[0], raw = await a.signTransaction({ to: t.to, data: t.data, value: BigInt(t.value || 0), gas: BigInt(t.gas), gasPrice: BigInt(t.gasPrice || 0), nonce: Number(t.nonce), chainId: 61999, type: "legacy" });
      const r = await (await p.request.post("https://studio.genlayer.com/api", { data: { jsonrpc: "2.0", id: id++, method: "eth_sendRawTransaction", params: [raw] } })).json();
      if (r.error) throw new Error(r.error.message); return r.result;
    });
    await p.addInitScript(() => { window.ethereum = { request: ({ method, params }) => window.walletAsk(method, params || []) }; });
  }
  await p.goto(url, { waitUntil: "domcontentloaded" });
  if (part === "look") {
    await p.waitForFunction(() => /Promise|not read/.test(document.querySelector("#example-box").textContent) && !/Loading/.test(document.querySelector("#real-list").textContent), null, { timeout: 60000 });
    console.log(await text("#example-box"), "\n--\n", await text("#real-list"));
    await p.click("#btn-day"); console.log("empty form:", await text("#form-error"));
    await p.click("#examples button"); await p.fill("#t-day", "19"); await p.click("#btn-open"); await p.waitForTimeout(500); console.log("no account:", await text("#form-error"));
    await p.fill("#lookup", "0x0e2d9d90c18ee5684b49e4d4c9ca808498c83c24"); await p.click("#btn-lookup");
    await p.waitForFunction(() => /Rehearsal copy/.test(document.querySelector("#record-list").textContent), null, { timeout: 60000 }); console.log(await text("#record-list"));
    await p.screenshot({ path: `${dir}/wide.png`, fullPage: true });
    await p.setViewportSize({ width: 390, height: 844 }); await p.waitForTimeout(400);
    console.log("sideways overflow on a phone:", await p.evaluate(() => document.documentElement.scrollWidth - innerWidth));
    await p.screenshot({ path: `${dir}/phone.png`, fullPage: true });
  }
  if (part === "day") {
    await account(); await p.fill("#t-validator", process.env.VALIDATOR); await p.fill("#t-day", process.env.DAY || "19"); await p.click("#btn-day"); await done("day");
    await p.waitForTimeout(1500); await p.click("#btn-day"); await p.waitForTimeout(6000); console.log("again:", (await text("#result")).slice(-90));
  }
  if (part === "promise") {
    await account(); await p.fill("#t-validator", process.env.VALIDATOR); await p.fill("#p-first", process.env.DAY || "17"); await p.fill("#p-days", "2"); await p.click("#btn-open"); await done("open");
    await p.getByRole("button", { name: "Do all steps" }).click();
    await p.waitForFunction(() => /FINISHED/.test(document.querySelector("#result").textContent) || /refused|did not/.test(document.querySelector("#life-note").textContent), null, { timeout: 500000 });
    console.log(await text("#life-note"), await text("#result")); await p.locator("#try").screenshot({ path: `${dir}/promise.png` });
  }
  if (part === "wallet") {
    await p.click("#btn-wallet"); await p.waitForFunction(() => document.querySelector("#wallet").textContent || !document.querySelector("#wallet-error").hidden, null, { timeout: 60000 });
    console.log(await text("#wallet"), await text("#wallet-error"));
    await p.fill("#t-validator", process.env.VALIDATOR); await p.fill("#p-first", process.env.DAY || "24"); await p.click("#btn-open-real");
    await p.waitForFunction(() => /refused|did not|Nothing|not confirm/.test(document.querySelector("#life-note").textContent), null, { timeout: 240000 }); console.log(await text("#life-note"), "|", await text("#wallet"));
    await p.waitForTimeout(500); await p.click("#btn-withdraw");
    await p.waitForFunction(() => /withdraw|Sending your balance/.test(document.querySelector("#life-what").textContent) && /refused|did not|Nothing|not confirm|Recorded/.test(document.querySelector("#life-note").textContent), null, { timeout: 240000 });
    await p.waitForTimeout(6000); console.log("withdraw:", await text("#life-note"), "|", await text("#wallet"));
  }
  await b.close();
})().catch((e) => { console.log("E2E error", e.message.slice(0, 600)); process.exit(1); });
