// Page of Validator Uptime Promise. Transaction plumbing reused from Brilliant Nodes' Trial Promise Lock page.
import "./style.css";
import { createClient, createAccount, generatePrivateKey, abi } from "genlayer-js";
import { studionet } from "genlayer-js/chains";
// Studio refuses a write without a fee distribution: writes go through genlayer-js 2 with a fee estimate.
import { createClient as createWriter, createAccount as createAccountW } from "genlayer-js-studio";
import { studionet as studionetW } from "genlayer-js-studio/chains";
import * as C from "./config.js";

const G = 10n ** 18n;
const $ = (id) => document.getElementById(id);
const el = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text !== undefined) n.textContent = String(text); return n; };
const link = (href, text) => { const a = el("a", null, text); a.href = href; a.target = "_blank"; a.rel = "noopener noreferrer nofollow"; return a; };
const RPC = studionet.rpcUrls.default.http[0];
const reader = createClient({ chain: studionet });
const store = { get: (k) => { try { return localStorage.getItem(k); } catch { return null; } }, set: (k, v) => { try { localStorage.setItem(k, v); } catch {} } };
const short = (e) => String((e && (e.shortMessage || e.message)) || e).slice(0, 300);

function plain(v) {
  if (v instanceof Map) return Object.fromEntries([...v.entries()].map(([k, x]) => [k, plain(x)]));
  if (Array.isArray(v)) return v.map(plain);
  if (typeof v === "bigint") return Number(v) > Number.MAX_SAFE_INTEGER ? v.toString() : Number(v);
  if (v && typeof v === "object") return Object.fromEntries(Object.entries(v).map(([k, x]) => [k, plain(x)]));
  return v;
}
async function read(address, functionName, args = []) {
  for (let i = 0; ; i++) {
    try { return plain(await reader.readContract({ address, functionName, args })); }
    catch (e) { if (i >= 3 || /C_[A-Z_]+:/.test(String(e?.message) + String(e?.details))) throw e; await new Promise((r) => setTimeout(r, 3000 * (i + 1))); }
  }
}

// ---------------------------------------------------------------- page text
$("repo-link").href = C.REPO; $("board-link").href = C.BOARD;
for (const [id, a] of [["real", C.REAL], ["rehearsal", C.REHEARSAL]]) { $(`${id}-addr`).textContent = a; $(`${id}-link`).href = `${C.EXPLORER}/address/${a}`; }
const RESULT = {
  SERVED: ["yes", "SERVED"], NO_DUTY: ["grey", "NOTHING TO DO"], EXCUSED: ["grey", "EXCUSED"], MISSED: ["unclear", "MISSED DUTY"], SUSPENDED: ["no", "SUSPENDED"], ABSENT: ["no", "ABSENT"],
};
for (const [what, key, cost] of [
  ["No missed duty, and at least one vote", "SERVED", "Nothing"],
  ["One or two missed duties", "MISSED", "Free up to the agreed number of days, then the agreed part"],
  ["Three or more missed duties, or three or more the day before", "SUSPENDED", "The agreed part"],
  ["No vote, no missed duty, and not on the list of active validators", "ABSENT", "The agreed part"],
  ["Active, but the network gave it nothing to do", "NO_DUTY", "Nothing"],
  ["At least one third of all active validators missed duties, or the suspension comes from such a day", "EXCUSED", "Nothing"],
]) { const tr = el("tr"), a = el("td"); a.append(pill(RESULT[key])); tr.append(el("td", null, what), a, el("td", null, cost)); $("results-table").append(tr); }
for (const [label, validator, day] of C.EXAMPLES) {
  const b = el("button", "secondary", label); b.type = "button"; b.addEventListener("click", () => { $("t-validator").value = validator; $("t-day").value = day; formError(""); }); $("examples").append(b);
}

// ---------------------------------------------------------------- accounts: a test account in this browser, or MetaMask
let me = null, wallet = null;
async function fund(address, least = 200n) {
  if (BigInt(await reader.getBalance({ address }).catch(() => 0n)) >= least * G) return;
  const body = `{"jsonrpc":"2.0","id":1,"method":"sim_fundAccount","params":["${address}",1000000000000000000000]}`;
  const j = await (await fetch(RPC, { method: "POST", headers: { "content-type": "application/json" }, body })).json();
  if (j.error) throw new Error(j.error.message || "faucet error");
}
$("btn-acct").addEventListener("click", async () => {
  $("acct-error").hidden = true; $("btn-acct").disabled = true;
  try {
    let key = store.get("vup.temp.me");
    if (!/^0x[0-9a-fA-F]{64}$/.test(key || "")) { key = generatePrivateKey(); store.set("vup.temp.me", key); }
    const a = { client: createWriter({ chain: studionetW, account: createAccountW(key) }), address: createAccount(key).address };
    await fund(a.address); me = a;
    $("addr").textContent = `You: ${a.address}`; $("btn-acct").textContent = "Test account ready"; formError("");
  } catch (e) { $("acct-error").textContent = `Could not get test GEN: ${short(e)}`; $("acct-error").hidden = false; $("btn-acct").disabled = false; }
});
$("btn-wallet").addEventListener("click", async () => {
  $("wallet-error").hidden = true;
  try {
    const eth = window.ethereum; if (!eth) throw new Error("No MetaMask found in this browser.");
    const [address] = await eth.request({ method: "eth_requestAccounts" });
    const chainId = `0x${studionetW.id.toString(16)}`;
    if ((await eth.request({ method: "eth_chainId" })) !== chainId) {
      await eth.request({ method: "wallet_addEthereumChain", params: [{ chainId, chainName: studionetW.name, rpcUrls: [RPC], nativeCurrency: studionetW.nativeCurrency, blockExplorerUrls: [C.EXPLORER] }] });
      await eth.request({ method: "wallet_switchEthereumChain", params: [{ chainId }] });
    }
    await fund(address); wallet = { client: createWriter({ chain: studionetW, account: address, provider: eth }), address };
    await showWallet();
    $("btn-open-real").disabled = $("btn-withdraw").disabled = false;
    eth.on?.("accountsChanged", () => location.reload());
  } catch (e) { $("wallet-error").textContent = short(e); $("wallet-error").hidden = false; }
});
async function showWallet() {
  const { balance } = await read(C.REAL, "balance_of", [wallet.address]);
  $("wallet").textContent = `Connected: ${wallet.address} · balance in the real copy: ${gen(balance)} test GEN`;
}

// ---------------------------------------------------------------- transaction life
const formError = (m) => { $("form-error").textContent = m; $("form-error").hidden = !m; };
const STEPS = [
  ["SENT", "Sent", "Signed in this browser and sent."], ["PENDING", "Queued", "Waiting for a leader."],
  ["PROPOSING", "Leader checks", "One computer reads the chain's records."],
  ["COMMITTING", "Validators check", "The others do the same on their own and vote."], ["REVEALING", "Votes counted", "Votes are opened and counted."],
  ["ACCEPTED", "Recorded", "A majority agreed; it is on the record."],
];
const ORDER = STEPS.map((s) => s[0]);
const BAD = { UNDETERMINED: "The validators did not agree, so nothing was recorded. You can send it again.", CANCELED: "The transaction was cancelled. Nothing changed.", LEADER_TIMEOUT: "The leader did not answer in time. Nothing was recorded.", VALIDATORS_TIMEOUT: "The validators did not answer in time. Nothing was recorded." };
const statusOf = (tx) => String(tx?.statusName ?? tx?.status_name ?? "").toUpperCase();
function drawSteps(cur, failed) {
  const ol = $("steps"); ol.replaceChildren(); const at = ORDER.indexOf(cur);
  STEPS.forEach(([key, title, help], i) => { const li = el("li"); li.className = failed && i >= Math.max(at, 0) ? (i === Math.max(at, 0) ? "failed" : "todo") : i < at || (i === at && key === "ACCEPTED") ? "done" : i === at ? "now" : "todo"; li.append(el("strong", null, title), el("span", null, help)); ol.append(li); });
}
function leaderAnswer(tx) {
  try {
    const lr = tx?.consensus_data?.leader_receipt; const r = (Array.isArray(lr) ? lr[0] : lr)?.result; if (!r) return null; const p = r.payload;
    if (r.status === "rollback") return { reverted: String(typeof p === "string" ? p : (p && p.readable) || "the call was refused") };
    if (p && Array.isArray(p.raw)) return { value: plain(abi.calldata.decode(new Uint8Array(p.raw))) };
    if (p && typeof p.readable === "string") return { value: p.readable.replace(/^"|"$/g, "") };
    return null;
  } catch { return null; }
}
function votesOf(tx) { const v = tx?.consensus_data?.votes || {}; const vals = Object.values(v); const voted = vals.filter((x) => x !== "idle"); return { agree: voted.filter((x) => x === "agree").length, total: voted.length }; }

let busy = false;
const lock = (on) => { busy = on; for (const b of document.querySelectorAll("button.primary, button.act, button.act0")) b.disabled = on || (b.classList.contains("act0") && !wallet); };
// Sends one call. Gives back {value} when it was recorded, or null; the page says what happened.
async function send(who, address, what, functionName, args, value = 0n) {
  if (busy) return null;
  formError("");
  if (!who) { formError('Press "Make my test account" first (step 1).'); $("form-error").scrollIntoView({ behavior: "smooth", block: "center" }); return null; }
  lock(true);
  $("life").hidden = false; $("result").replaceChildren(); $("life-what").textContent = what;
  $("life-hash").replaceChildren(); $("life-votes").textContent = ""; $("life-note").textContent = who === wallet ? "Waiting for your wallet…" : "Signing in this browser…"; drawSteps("", false);
  $("life").scrollIntoView({ behavior: "smooth", block: "nearest" });
  const stop = (note, at = "SENT") => { drawSteps(at, true); $("life-note").textContent = note; lock(false); return null; };
  let hash, fees;
  try {
    // A withdrawal sends coins out of the contract, so its message needs its own allocation: the network's simulation works it out.
    const e = functionName === "withdraw" ? await who.client.estimateTransactionFeesForWrite({ address, functionName, args, value }) : await who.client.estimateTransactionFees();
    fees = { distribution: e.distribution, feeValue: e.feeValue, ...(e.messageAllocations ? { messageAllocations: e.messageAllocations } : {}) };
  } catch (e) { return stop(`Nothing was sent. ${short(e)}`); }
  try { hash = await who.client.writeContract({ address, functionName, args, value, fees }); }
  catch (e) { return stop(`The network did not confirm the send (${short(e)}). It may still have gone out: look at the records in a minute before sending again.`); }
  $("life-hash").append(el("span", null, "Transaction "), el("code", null, hash), el("span", null, " · "), link(`${C.EXPLORER}/tx/${hash}`, "see it on the explorer"));
  drawSteps("SENT", false);
  let last = "SENT", fin = null; const start = Date.now();
  while (Date.now() - start < 10 * 60 * 1000) {
    $("life-note").textContent = `Sent ${Math.round((Date.now() - start) / 1000)} seconds ago. This usually takes less than a minute.`;
    await new Promise((r) => setTimeout(r, 4000));
    let tx; try { tx = await reader.getTransaction({ hash }); } catch { continue; }
    const st = statusOf(tx); if (st && st !== last && ORDER.includes(st)) { last = st; drawSteps(st, false); }
    const noMaj = ["NO_MAJORITY", "MAJORITY_DISAGREE", "MAJORITY_TIMEOUT", "DETERMINISTIC_VIOLATION"].includes(String(tx?.resultName ?? tx?.result_name ?? "").toUpperCase());
    if ((st === "ACCEPTED" || st === "FINALIZED") && noMaj) { fin = { ok: false, st: "UNDETERMINED" }; break; }
    if (st === "ACCEPTED" || st === "FINALIZED") { fin = { ok: true, tx }; break; }
    if (BAD[st]) { fin = { ok: false, st }; break; }
  }
  if (!fin) { lock(false); $("life-note").textContent = "Not finished after ten minutes. It may still finish: look at the records later."; return null; }
  if (!fin.ok) return stop(BAD[fin.st], last);
  const a = leaderAnswer(fin.tx), v = votesOf(fin.tx);
  if (v.total) $("life-votes").textContent = `Votes: ${v.agree} of the ${v.total} computers that voted agreed.`;
  if (a && a.reverted) return stop(`The contract refused it. ${a.reverted}`, "REVEALING");
  $("life-note").textContent = "Recorded."; lock(false);
  return { value: a && a.value };
}
// The read node can lag the accepted state by a few seconds.
async function later(fn) { for (let i = 0; ; i++) { try { return await fn(); } catch (e) { if (i >= 6) throw e; await new Promise((r) => setTimeout(r, 2000)); } } }
const put = (id, ...nodes) => $(id).replaceChildren(...nodes);

// ---------------------------------------------------------------- the forms
const isAddress = (t) => /^0x[0-9a-fA-F]{40}$/.test(t);
const validatorIn = () => { const t = $("t-validator").value.trim(); if (isAddress(t)) return t; formError("Type the validator's address: 0x and 40 characters, or press one of the examples."); return null; };
const wholeIn = (id, low, high, what) => { const s = $(id).value.trim(); const n = /^[0-9]{1,9}$/.test(s) ? Number(s) : -1; if (n >= low && n <= high) return n; formError(`${what}: write a whole number from ${low} to ${high}.`); return null; };
$("btn-day").addEventListener("click", async () => {
  formError(""); const v = validatorIn(); if (!v) return; const d = wholeIn("t-day", 3, 999999, "Day number"); if (d === null) return;
  try { put("result", dayCard(await read(C.REHEARSAL, "get_validator_day", [v, d]), "Read earlier. A day is read only once, so this record does not change.")); $("life").hidden = true; return; } catch { /* not read yet */ }
  for (const n of [d - 1, d]) if (!(await networkDay(me, C.REHEARSAL, n))) return;
  const r = await send(me, C.REHEARSAL, `Reading day ${d} of ${v}`, "read_validator_day", [v, d]);
  if (r) put("result", dayCard(await later(() => read(C.REHEARSAL, "get_validator_day", [v, d]))));
});
// A validator's day needs the network's records of that day and of the day before.
async function networkDay(who, address, day) {
  const known = (n) => read(address, "get_network_day", [n]).catch(() => null);
  if (await known(day)) return true;
  let from = day; // the start of a day is known once one of the two days before it was read
  while (from > 2 && !(await known(from - 1)) && !(await known(from - 2))) from -= 1;
  for (let n = from; n <= day; n = n < day && n + 2 > day ? day : n + 2) if (!(await known(n)) && !(await send(who, address, `Reading network day ${n}`, "read_network_day", [n]))) return false;
  return true;
}
function promiseIn() {
  const v = validatorIn(); if (!v) return null;
  const out = [];
  for (const q of [["p-first", 3, 999999, "First day"], ["p-days", 2, 30, "Number of days"], ["p-deposit", 1, 100000, "Deposit"], ["p-free", 0, 5, "Free missed days"], ["p-missed", 1, 100, "Missed day"], ["p-suspended", 1, 100, "Suspended day"], ["p-penalty", 1, 100, "Serious penalty"]]) { const n = wholeIn(...q); if (n === null) return null; out.push(n); }
  const [first, days, deposit, free, missed, suspended, penalty] = out;
  if (suspended < missed || penalty < suspended) { formError("A suspended day costs at least as much as a missed day, and a serious penalty at least as much as a suspended day."); return null; }
  return { deposit: BigInt(deposit) * G, args: [v, BigInt(deposit) * G, first, days, free, missed, suspended, penalty] };
}
async function openPromise(who, address) {
  formError(""); const p = promiseIn(); if (!p) return;
  if (!who) { await send(who); return; }
  const have = BigInt((await read(address, "balance_of", [who.address])).balance);
  if (have < p.deposit) { try { await fund(who.address, p.deposit / G + 10n); } catch (e) { formError(`Could not get test GEN: ${short(e)}`); return; } if (!(await send(who, address, "Adding the deposit to your balance", "fund", [], p.deposit - have))) return; }
  const r = await send(who, address, "Locking the deposit and making the promise", "open_promise", p.args);
  if (r && r.value) put("result", await later(async () => promiseCard(await read(address, "get_promise", [r.value.promise]), address)));
  if (who === wallet) { showWallet().catch(() => {}); realList(); }
}
$("btn-open").addEventListener("click", () => openPromise(me, C.REHEARSAL));
$("btn-open-real").addEventListener("click", () => openPromise(wallet, C.REAL));
$("btn-withdraw").addEventListener("click", async () => { if (await send(wallet, C.REAL, "Sending your balance to your account", "withdraw", [])) showWallet().catch(() => {}); });

// ---------------------------------------------------------------- showing records (all text is set as plain text, never as HTML)
function pill([cls, word]) { return el("span", `pill ${cls}`, word); }
const gen = (s) => { const n = BigInt(s), f = (n % G).toString().padStart(18, "0").slice(0, 4).replace(/0+$/, ""); return `${n / G}${f ? `.${f}` : ""}`; };
const when = (at) => `${at.slice(0, 10)}, ${at.slice(11, 16)} UTC`;
function facts(rows) { const dl = el("dl", "facts"); for (const [k, v] of rows) { dl.append(el("dt", null, k)); const dd = el("dd"); dd.append(v); dl.append(dd); } return dl; }
function table(rows) { const t = el("table"), box = el("div", "scroll"); rows.forEach((cells, i) => { const tr = el("tr"); for (const x of cells) { const d = el(i ? "td" : "th"); d.append(x); tr.append(d); } t.append(tr); }); box.append(t); return box; }
function why(r) {
  if (r.result === "SUSPENDED" && r.strikes < 3) return `${r.strikes_before} missed duties the day before, so Clarke kept it suspended`;
  return `${r.strikes} missed ${r.strikes === 1 ? "duty" : "duties"}, ${r.votes} ${r.votes === 1 ? "vote" : "votes"}`;
}
function dayCard(r, note) {
  const c = el("div", "check"), h = el("div", "check-head"); h.append(el("strong", null, `Day ${r.day}`), pill(RESULT[r.result])); c.append(h);
  c.append(facts([["Validator", el("code", null, r.validator)], ["The chain shows", why(r)], ["Read", when(r.read_at)]]));
  if (note) c.append(el("p", "small", note));
  return c;
}
const CAUSE = { NETWORK_PROVIDER: "network provider", SERVER: "server", SOFTWARE: "software", PLANNED_WORK: "planned work", OTHER: "other" };
const STATE = { RUNNING: ["unclear", "RUNNING"], CLOSED: ["yes", "FINISHED"], UNFINISHED: ["grey", "ENDED WITHOUT ALL READINGS"], TAKEN_BACK: ["grey", "CLOSED"] };
const STEP = { read_network_day: "Reading the network's day", read_validator_day: "Reading the validator's day", settle: "Applying the days that were read", check_penalties: "Looking for heavier penalties, then giving back the rest" };
function promiseCard(p, address, live = true) {
  const c = el("div", "check"), h = el("div", "check-head"); h.append(el("strong", null, `Promise ${p.promise}`), pill(STATE[p.state])); c.append(h);
  if (address === C.REHEARSAL) c.append(el("p", "small", "Rehearsal copy: this validator did not make this promise. The records are real."));
  c.append(facts([["Validator", el("code", null, p.validator)], ["Days", `${p.first_day} to ${p.last_day}`], ["Deposit", `${gen(p.deposit)} test GEN`],
    ["Agreed", `${p.free_missed} missed ${p.free_missed === 1 ? "day is" : "days are"} free, then ${p.missed_percent}% for a missed day, ${p.suspended_percent}% for a suspended or absent day, ${p.penalty_percent}% for a serious penalty`],
    ["For the stakers", `${gen(p.to_stakers)} test GEN`], [p.state === "RUNNING" ? "Still locked" : "Given back", `${gen(p.state === "RUNNING" ? p.left : p.given_back)} test GEN`]]));
  if (p.days.length) c.append(table([["Day", "Result", "For the stakers"], ...p.days.map((d) => [String(d.day), pill(RESULT[d.result]), d.nobody_staked ? "Nobody had coins with it, so nothing" : d.to_stakers === "0" ? "Nothing" : `${gen(d.to_stakers)} test GEN (${d.percent}%)`])]));
  for (const x of p.serious || []) c.append(el("p", "review", `Serious penalty on day ${x.day}: ${gen(x.to_stakers)} test GEN for the stakers.`));
  for (const d of p.days) for (const n of d.notes) c.append(el("p", "small", `The validator's own note on day ${d.day} (its own data, not checked): ${n.start} to ${n.end} UTC, cause: ${CAUSE[n.cause] || n.cause}.`));
  for (const pot of p.pots) c.append(el("p", "small", `Day ${pot.day}: ${gen(pot.paid)} of ${gen(pot.amount)} test GEN collected so far.`));
  if (!live) return c;
  const who = () => (address === C.REAL ? wallet || me : me);
  const again = async () => put("result", await later(async () => promiseCard(await read(address, "get_promise", [p.promise]), address)));
  if (p.state === "RUNNING") {
    const b = el("button", "act", "Do the next step"), all = el("button", "act", "Do all steps"); b.type = all.type = "button";
    const step = async () => {
      const n = await read(address, "next_step", [p.promise]); if (!n.call) return false;
      const r = await send(who(), address, `${STEP[n.call]}${n.call === "read_network_day" ? ` ${n.args[0]}` : n.call === "read_validator_day" ? ` ${n.args[1]}` : ""}`, n.call, n.args);
      if (r) await again(); return Boolean(r);
    };
    b.addEventListener("click", step);
    all.addEventListener("click", async () => { while (await step()) await new Promise((r) => setTimeout(r, 2500)); });
    c.append(b, all);
  }
  if (p.pots.length && p.state !== "TAKEN_BACK") {
    c.append(el("p", "small", "Pay a staker its share. Anyone can press this; the coins go to the staker's balance here."));
    const row = el("div", "row"), who2 = el("input", "wide"); who2.placeholder = "Staker's address, 0x…"; who2.maxLength = 42; who2.setAttribute("aria-label", "Staker's address"); row.append(who2);
    for (const d of [...new Set(p.pots.map((x) => x.day))]) { const b = el("button", "act", `Pay for day ${d}`); b.type = "button"; b.addEventListener("click", async () => { if (!isAddress(who2.value.trim())) { who2.focus(); return; } if (await send(who(), address, `Paying a staker for day ${d}`, "collect", [p.promise, d, who2.value.trim()])) await again(); }); row.append(b); }
    c.append(row);
  }
  return c;
}
async function realList() {
  try {
    const { promises, total } = await read(C.REAL, "recent_promises", [0, 5]);
    const cards = []; for (const x of promises) cards.push(promiseCard(await read(C.REAL, "get_promise", [x.promise]), C.REAL));
    put("real-list", ...(total ? cards : [el("p", "small", "No real promise yet.")]));
  } catch (e) { put("real-list", el("p", "error", `Could not read the contract: ${short(e)}`)); }
}

// ---------------------------------------------------------------- records
let asked = 0;
async function lookup(v) {
  const mine = ++asked; put("record-list", el("p", "small", "Loading…"));
  try {
    const out = [];
    for (const [name, address] of [["Real copy", C.REAL], ["Rehearsal copy", C.REHEARSAL]]) {
      const t = await read(address, "track_record", [v, 0, 10]), box = el("div", "check");
      box.append(el("strong", null, name));
      if (!t.total) box.append(el("p", "small", "No day of this validator has been read here yet."));
      else { box.append(el("p", "small", `${t.total} ${t.total === 1 ? "day" : "days"} read: ${Object.entries(t.results).filter(([, n]) => n).map(([k, n]) => `${RESULT[k][1].toLowerCase()} ${n}`).join(", ")}.${t.total > 10 ? " The last 10 readings:" : ""}`), table([["Day", "Result", "The chain shows"], ...t.days.map((d) => [String(d.day), pill(RESULT[d.result]), why(d)])])); }
      out.push(box);
    }
    if (mine === asked) put("record-list", ...out);
  } catch (e) { if (mine === asked) put("record-list", el("p", "error", `Could not read the contract: ${short(e)}`)); }
}
$("btn-lookup").addEventListener("click", () => { const v = $("lookup").value.trim(); if (isAddress(v)) lookup(v); else { asked++; put("record-list", el("p", "error", "An address is 0x and 40 characters.")); } });
read(C.REHEARSAL, "get_promise", [C.EXAMPLE]).then((p) => put("example-box", promiseCard(p, C.REHEARSAL, false))).catch((e) => put("example-box", el("p", "error", `Could not read the example: ${short(e)}`)));
realList();
