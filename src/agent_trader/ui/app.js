// Affiche ce que renvoie le labo. Aucun calcul de performance ici : seulement de la mise en forme.
import { lineChart } from "/chart.js";

const token = document.querySelector("meta[name=lab-token]").content;
const main = document.getElementById("main");
const notice = document.getElementById("notice");
const TABS = { paper: "Compte fictif", sprint: "Défi", lessons: "Leçons", work: "L'agent au travail", market: "Marché", reports: "Rapports" };
const OUTCOMES = { supported: "Confirmée", refuted: "Réfutée", inconclusive: "Non concluante" };
const VERDICTS = { above: "au-dessus", below: "en dessous", inconclusive: "non concluant" };
const TRENDS = { up: "hausse", down: "baisse", mixed: "indécise" };
const LEVELS = { low: "faible", normal: "normale", high: "forte" };
const DAY = 86_400_000;

let tab = TABS[location.hash.slice(1)] ? location.hash.slice(1) : "paper";
let state = null;
let pulse = null;
let sprints = null;
let form = null; // gardé entre deux affichages : ne pas effacer un texte en cours

/* ---------- outils ---------- */

export function h(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(props)) {
    if (value === undefined || value === null || value === false) continue;
    if (name.startsWith("on")) node.addEventListener(name.slice(2), value);
    else if (name === "class") node.className = value;
    else if (name in node && typeof value !== "string") node[name] = value;
    else node.setAttribute(name, value);
  }
  node.append(...children.flat().filter((child) => child !== null && child !== undefined && child !== false));
  return node;
}

const number = (value, digits) => value.toLocaleString("fr-FR", { minimumFractionDigits: digits, maximumFractionDigits: digits });
const money = (value) => `${number(value, 2)} $`;
const share = (value) => `${number(value * 100, 0)} %`;
const change = (value) => `${value > 0 ? "+" : ""}${number(value * 100, 1)} %`;
const day = (ms) => new Date(ms).toLocaleDateString("fr-FR", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
const moment = (ms) => new Date(ms).toLocaleString("fr-FR", { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
const plural = (count, word) => `${number(count, 0)} ${word}${count > 1 ? "s" : ""}`;

async function api(path, body) {
  const options = { headers: { "X-Lab-Token": token } };
  if (body) {
    options.method = "POST";
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }
  const response = await fetch(`/api/${path}`, options);
  if (response.status === 403) throw new Error("L'interface a été relancée : rechargez cette page.");
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.error);
  return payload;
}

function say(text, bad = false) {
  notice.textContent = text;
  notice.className = bad ? "bad" : "";
  notice.hidden = !text;
}

async function act(button, path, body, done) {
  button.disabled = true;
  document.body.classList.add("busy");
  try {
    const result = await api(path, body);
    say(done(result));
    await refresh();
    return true;
  } catch (error) {
    say(error.message, true);
    return false;
  } finally {
    button.disabled = false;
    document.body.classList.remove("busy");
  }
}

/* ---------- compte fictif ---------- */

function paperView() {
  const cards = [account("agent", "L'agent")];
  if (state.learner) cards.push(account("learner", "L'agent avec carnet"));
  cards.push(account("user", "Vous"));
  return [h("div", { class: "columns" }, cards)];
}

function account(owner, title) {
  const data = state[owner];
  const card = h("section", { class: `card ${owner}`, "aria-label": title }, h("h2", { class: "who" }, title));
  if (!data) {
    card.append(owner === "user" ? startForm() : h("p", { class: "muted" }, "Pas encore de compte. Dans un terminal : trader paper start BTCUSDT"));
    return card;
  }
  const capital = data.agent ? data.agent.final_equity : data.capital;
  card.append(
    h("div", {}, h("div", { class: "hero" }, money(capital)), h("p", { class: "muted" }, `${money(data.capital)} au départ, le ${day(data.start)}${data.stopped_at ? `. Arrêté le ${day(data.stopped_at)}` : ""}`)),
  );
  if (data.agent) card.append(...results(owner, title, data));
  else card.append(h("p", { class: "box" }, `Le compte démarre à l'ouverture du ${moment(data.start)}. Premiers résultats 24 h plus tard, après « Actualiser les prix ».`));
  if (owner === "user") card.append(userActions(data));
  card.append(decisions(data));
  return card;
}

function results(owner, title, data) {
  const { agent, buy_hold: hold, random } = data;
  const start = [data.start, ...Array(5).fill(data.capital)];
  const color = owner === "user" ? "user" : "agent";
  return [
    h("dl", { class: "facts" },
      fact("Résultat", change(agent.total_return), agent.total_return),
      fact("Acheter et garder", change(hold.total_return)),
      fact("Investi", share(agent.exposure)),
      fact("Pire baisse", change(agent.max_drawdown)),
      fact("Frais", money(agent.fees)),
      fact("Ordres refusés", String(agent.rejected_orders))),
    h("p", {}, `Fait mieux que ${random.beaten_by_agent} joueurs au hasard sur ${random.count}. `,
      h("span", { class: "muted" }, data.comparison ? `Lecture : ${VERDICTS[data.comparison.verdict]}.` : `${plural(data.days, "jour")} : trop court pour conclure, il en faut 180.`)),
    lineChart({
      title: `Valeur du compte, ${title}`,
      rows: [start, ...data.curve],
      series: [{ column: 1, name: title, color }, { column: 2, name: "Acheter et garder", color: "hold" }, { column: 4, name: "Hasard (milieu)", color: "random" }],
      band: { low: 3, high: 5, name: "Hasard, 8 cas sur 10" },
      format: money,
      day,
    }),
  ];
}

function fact(label, value, sign = 0) {
  return h("div", {}, h("dt", {}, label), h("dd", { class: sign > 0 ? "up" : sign < 0 ? "down" : "" }, value));
}

const target = (exposure) => exposure === null ? "Ne rien changer" : exposure === 0 ? "Tout vendre, rester en liquidités" : exposure === 1 ? "Tout investir" : `Investir ${share(exposure)}`;

function decisions(data) {
  const rows = [...data.decisions].reverse();
  const outcome = { true: "le prix a monté", false: "le prix n'a pas monté" };
  return h("div", {}, h("h3", {}, "Décisions"),
    rows.length === 0 ? h("p", { class: "muted" }, "Aucune pour l'instant.") :
    folded(`decisions-${data.account_id}`, rows, 3, "Décisions plus anciennes", (item) => h("li", {},
      h("div", { class: "row" }, h("strong", {}, target(item.exposure)), h("small", {}, `${item.executed ? "Exécutée" : "Prévue"} : ${moment(item.execute_at)}`)),
      h("p", { class: "prewrap" }, item.reason),
      item.review ? h("p", { class: "prewrap" }, `Bilan de la décision du ${day(item.review.of)} : ${item.review.text} (${REASONING[item.review.reasoning]})`) : null,
      h("small", {}, `Chances de hausse annoncées : ${share(item.probability_up)}. Après 7 jours : ${outcome[item.was_up] ?? "pas encore connu"}.`))),
    data.forecasts.brier === null ? null : h("small", {}, `Score des prévisions : ${number(data.forecasts.brier, 2)} (0 parfait, 0,25 comme à pile ou face), sur ${plural(data.forecasts.count, "prévision")}${data.forecasts.enough ? "" : " ; trop peu pour juger"}.`));
}

function folded(key, rows, count, label, render) {
  const list = (part) => h("ul", { class: "list" }, part.map(render));
  return [list(rows.slice(0, count)), rows.length > count ? h("details", { "data-key": key }, h("summary", {}, `${label} (${rows.length - count})`), list(rows.slice(count))) : null];
}

function startForm() {
  const input = h("input", { type: "number", id: "capital", min: "5", step: "any", value: "10", required: true });
  const button = h("button", { class: "main" }, "Ouvrir mon compte fictif");
  return h("form", {
    onsubmit: (event) => {
      event.preventDefault();
      act(button, "start", { capital: input.valueAsNumber }, (made) => `Compte ouvert. Il démarre le ${moment(made.start)}. Vous pouvez déjà décider.`);
    },
  }, h("p", {}, "Jouez contre l'agent, avec les mêmes règles et le même marché : le Bitcoin."),
    h("div", {}, h("label", { class: "title", for: "capital" }, "Capital fictif, en dollars"), input), h("div", { class: "buttons" }, button));
}

function userActions(data) {
  if (data.stopped_at) return startForm();
  const last = data.decisions.at(-1);
  if (last && last.execute_at > Date.now()) {
    form = null;
    return h("div", { class: "box" }, h("strong", {}, `C'est noté : ${target(last.exposure).toLowerCase()}.`), h("p", {}, `Exécution à l'ouverture du ${moment(last.execute_at)}. Vous pourrez décider à nouveau ensuite.`), stopControl());
  }
  const key = `${data.account_id}:${data.as_of}`;
  if (form?.key !== key) form = { key, node: decisionForm(data) };
  return form.node;
}

function decisionForm(data) {
  const equity = data.agent ? data.agent.final_equity : data.capital;
  const invested = data.agent ? data.agent.exposure : 0;
  let exposure = null;
  const part = h("input", { type: "range", min: "5", max: "95", step: "5", value: "75", "aria-label": "Part du capital à investir" });
  const partText = h("span", {}, "Investir 75 %");
  const warning = h("small", { class: "down", hidden: true }, `Ordre trop petit : la plateforme refuse sous ${money(data.min_notional)}.`);
  const check = () => {
    const amount = exposure === null ? 0 : Math.abs(exposure - invested) * equity;
    warning.hidden = amount === 0 || amount > data.min_notional * 1.01;
  };
  const option = (label, pick, checked) => h("label", { class: "choice" }, h("input", { type: "radio", name: "exposure", checked, onchange: () => { exposure = pick(); check(); } }), label);
  const custom = option(partText, () => part.valueAsNumber / 100);
  part.addEventListener("input", () => {
    partText.textContent = `Investir ${part.value} %`;
    custom.querySelector("input").checked = true;
    exposure = part.valueAsNumber / 100;
    check();
  });
  const odds = h("input", { type: "range", id: "odds", min: "0", max: "100", step: "5", value: "50" });
  const oddsText = h("strong", {}, "50 %");
  odds.addEventListener("input", () => { oddsText.textContent = `${odds.value} %`; });
  const reason = h("textarea", { id: "reason", minLength: 10, maxLength: 2000, required: true, placeholder: "Ce que je vois, et ce qui me donnerait tort" });
  const confirm = h("div", { class: "box", hidden: true });
  const submit = h("button", { class: "main" }, "Enregistrer ma décision");
  const fields = h("fieldset", {},
    h("div", {}, h("p", { class: "title" }, h("strong", {}, "Que faire de votre argent fictif ?")),
      h("div", { class: "choices", role: "radiogroup", "aria-label": "Décision" },
        option("Ne rien changer", () => null, true), option("Acheter : tout investir", () => 1), option("Vendre : tout en liquidités", () => 0), custom, part, warning)),
    h("div", {}, h("label", { class: "title", for: "odds" }, "Chances que le prix monte en 7 jours : ", oddsText), odds),
    h("div", {}, h("label", { class: "title", for: "reason" }, "Pourquoi ?"), reason), h("div", { class: "buttons" }, submit));
  const release = () => { confirm.hidden = true; fields.disabled = false; };
  return h("form", {
    onsubmit: (event) => {
      event.preventDefault();
      if (reason.value.trim().length < 10) { say("Écrivez votre raison en 10 caractères au moins.", true); return; }
      const send = h("button", { type: "button", class: "main" }, "Confirmer");
      send.addEventListener("click", async () => {
        const body = { exposure, probability_up: odds.valueAsNumber / 100, reason: reason.value };
        if (!await act(send, "decide", body, (saved) => `Décision enregistrée, exécutée le ${moment(saved.execute_at)}.`)) release();
      });
      fields.disabled = true;
      confirm.hidden = false;
      confirm.replaceChildren(h("p", {}, h("strong", {}, `${target(exposure)}. `), "Une décision enregistrée est définitive. Elle s'exécute à la prochaine ouverture, à minuit UTC."),
        h("div", { class: "buttons" }, send, h("button", { type: "button", onclick: release }, "Modifier")));
      send.focus();
    },
  }, fields, confirm, stopControl());
}

function stopControl() {
  const button = h("button", { type: "button" }, "Arrêter définitivement ce compte");
  button.addEventListener("click", () => act(button, "stop", {}, () => "Votre compte est arrêté. Vous pouvez en ouvrir un autre."));
  return h("details", {}, h("summary", {}, "Arrêter mon compte"), button);
}

/* ---------- agent ---------- */

const ACTIONS = {
  lab_status: () => "Regarde l'état du labo",
  sync_data: (a) => `Met à jour les prix de ${a.symbol}`,
  get_candles: (a) => `Lit les bougies de ${a.symbol}`,
  analyze_market: (a) => `Analyse le marché ${a.symbol}`,
  propose_hypothesis: () => "Écrit une hypothèse",
  run_backtest: (a) => `Teste la stratégie ${a.strategy} sur ${a.symbol}`,
  check_robustness: (a) => `Cherche les failles du test ${a.run_id}`,
  conclude_hypothesis: (a) => `Conclut l'hypothèse n° ${a.hypothesis_id}`,
  read_journal: () => "Relit le journal",
  write_report: () => "Écrit un rapport",
  paper_status: () => "Consulte son compte fictif",
  paper_decide: () => "Prend une décision fictive",
};

function workView() {
  return [h("div", { class: "columns" }, h("section", { class: "card", id: "calls" }, ...calls()), hypotheses()), runs()];
}

function calls() {
  const list = pulse?.calls ?? [];
  const last = list[0];
  const active = last && Date.now() - last.created_at < 60_000;
  const head = [h("h2", {}, "En direct"), h("p", { class: `live ${active ? "on" : ""}` }, active ? "L'agent travaille" : last ? `Au repos. Dernière action : ${moment(last.created_at)}` : "Aucune action enregistrée pour l'instant")];
  if (!last) return [...head, h("p", { class: "muted" }, "Dans Claude Code, demandez par exemple : « Que penses-tu du Bitcoin en ce moment ? Fais-moi un rapport. » Chaque étape s'affichera ici.")];
  const sessions = [];
  for (const call of list) {
    if (sessions.at(-1)?.id !== call.session) sessions.push({ id: call.session, calls: [] });
    sessions.at(-1).calls.push(call);
  }
  return [...head, ...sessions.map(({ calls }) => h("div", {},
    h("h3", {}, `Session du ${moment(calls.at(-1).created_at)}`),
    h("ul", { class: "list" }, calls.map(callRow))))];
}

function callRow(call) {
  let args = {};
  try { args = JSON.parse(call.arguments); } catch { /* arguments tronqués */ }
  const details = call.arguments === "{}" ? null : h("details", { "data-key": `call-${call.id}` }, h("summary", {}, "Détails"), h("pre", {}, Object.entries(args).length ? Object.entries(args).map(([key, value]) => `${key} : ${typeof value === "string" ? value : JSON.stringify(value)}`).join("\n") : call.arguments));
  return h("li", { "data-call": String(call.id) },
    h("div", { class: "row" }, h("span", {}, ACTIONS[call.tool]?.(args) ?? call.tool), h("small", {}, `${new Date(call.created_at).toLocaleTimeString("fr-FR")} · ${number(call.duration_ms / 1000, 1)} s`)),
    call.error ? h("p", { class: "down" }, `Refusé : ${call.error}`) : null, details);
}

function hypotheses() {
  return h("section", { class: "card" }, h("h2", {}, "Ses hypothèses"),
    state.hypotheses.length === 0 ? h("p", { class: "muted" }, "Aucune. L'agent doit écrire ce qu'il croit avant de tester.") :
    h("ul", { class: "list" }, state.hypotheses.map((item) => h("li", {},
      h("div", { class: "row" }, h("strong", {}, `N° ${item.hypothesis_id}`), h("span", { class: "tag" }, item.conclusion ? OUTCOMES[item.conclusion.outcome] : "En cours")),
      h("p", {}, item.statement),
      h("small", {}, `Attendu : ${VERDICTS[item.expected]}, confiance ${share(item.confidence)}, ${plural(item.runs.length, "test")}`),
      h("details", { "data-key": `idea-${item.hypothesis_id}` }, h("summary", {}, "Raisonnement"), h("p", { class: "prewrap" }, item.reasoning), h("p", { class: "prewrap" }, `Tort si : ${item.refuted_if}`), item.conclusion ? h("p", { class: "prewrap" }, `Conclusion : ${item.conclusion.explanation}`) : null)))));
}

function runs() {
  const params = (run) => Object.entries(run.params).map(([key, value]) => `${key}=${value}`).join(", ");
  return h("section", { class: "card" }, h("h2", {}, "Tests récents"),
    h("p", { class: "muted" }, `${plural(state.trials, "configuration")} au total. Plus il y en a, plus un bon résultat peut venir du hasard.`),
    state.runs.length === 0 ? null : table(["Test", "Marché", "Stratégie", "Résultat", "Acheter et garder", "Lecture"],
      state.runs.map((run) => [run.run_id, `${run.symbol} ${run.interval}`, `${run.strategy} ${params(run)}`, change(run.total_return), change(run.hold_return), VERDICTS[run.verdict] ?? "trop court"]), [3, 4]));
}

export function table(head, rows, numeric = []) {
  return h("div", { class: "scroll", tabindex: "0", role: "region", "aria-label": "Tableau" }, h("table", {}, h("thead", {}, h("tr", {}, head.map((cell) => h("th", { scope: "col" }, cell)))),
    h("tbody", {}, rows.map((row) => h("tr", {}, row.map((cell, index) => h("td", { class: numeric.includes(index) ? "num" : "" }, cell)))))));
}

/* ---------- défi ---------- */

const clock = (ms) => new Date(ms).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" });
const KINDS = { buy: "Achète", sell: "Vend", thought: "Attend", review: "Fait son bilan" };
let sprintForm = null;
let chosen = null;

function sprintView() {
  if (!sprints) return [h("section", { class: "card" }, h("p", { class: "muted" }, "Chargement…"))];
  const [latest, ...older] = sprints.items;
  const running = latest && latest.ended_at === null;
  const current = sprints.items.find((item) => item.sprint_id === chosen) ?? latest;
  if (running) sprintForm = null;
  else sprintForm ??= newSprint();
  return [
    h("div", { class: "columns" }, current && sprintCard(current), running ? sprintNotes(current) : h("section", { class: "card" }, h("h2", {}, "Nouveau défi"), sprintForm)),
    !running && current && sprintNotes(current),
    older.length > 0 && h("section", { class: "card" }, h("h2", {}, "Tous les défis"), h("ul", { class: "list" }, sprints.items.map((item) => h("li", {}, h("div", { class: "row" },
      h("div", {}, h("strong", {}, `N° ${item.sprint_id}, ${item.model}`), h("p", {}, sprintResult(item)), h("small", {}, moment(item.created_at))),
      h("button", { type: "button", "aria-pressed": String(item === current), onclick: () => { chosen = item.sprint_id; draw(); } }, item === current ? "Ouvert" : "Voir")))))),
  ];
}

function sprintResult(item) {
  const goal = `objectif ${money(item.capital * (1 + item.goal))} en ${item.minutes} min`;
  if (item.ended_at === null) return `En cours, ${goal}`;
  if (item.result?.final === undefined) return item.result?.error ?? "Sans résultat";
  return `${money(item.capital)} devenus ${money(item.result.final)}, ${goal} : ${item.result.reached ? "atteint" : "manqué"}`;
}

function sprintCard(item) {
  const points = item.events.filter((event) => event.value !== undefined);
  const last = points.at(-1);
  const result = item.result ?? {};
  const value = result.final ?? last?.value ?? item.capital;
  const orders = item.events.filter((event) => event.kind === "buy" || event.kind === "sell");
  const started = item.events[0]?.time;
  const ended = item.ended_at !== null;
  const rest = started ? Math.max(0, Math.ceil((started * 1000 + item.minutes * 60_000 - Date.now()) / 60_000)) : item.minutes;
  const status = !started && !ended ? "Démarrage…" : !ended ? (item.stop_requested ? "Arrêt en cours…" : `En direct, ${plural(rest, "minute")} restantes`) : result.final === undefined ? result.error : result.reached ? "Objectif atteint" : "Objectif manqué";
  return h("section", { class: "card agent" }, h("h2", { class: "who" }, `Défi n° ${item.sprint_id}, ${item.model}`),
    h("p", { class: `live ${ended ? "" : "on"}` }, status),
    h("div", {}, h("div", { class: "hero" }, money(value)), h("p", { class: "muted" }, `${money(item.capital)} au départ. Objectif : ${money(item.capital * (1 + item.goal))} en ${item.minutes} minutes.`)),
    h("dl", { class: "facts" }, fact("Résultat", signed(value / item.capital - 1), value - item.capital), last ? fact("Acheter et garder", signed((result.hold ?? last.hold) / item.capital - 1)) : null, fact("Ordres", String(orders.length)), fact("Frais", money(orders.reduce((sum, order) => sum + order.fee, 0)))),
    result.random_count ? h("p", {}, `Sur ${result.random_count} joueurs au hasard : ${result.random_beaten} ont fait moins bien, ${result.random_ahead} mieux, ${result.random_count - result.random_beaten - result.random_ahead} pareil. `, h("span", { class: "muted" }, `Objectif atteint par ${result.random_reached} d'entre eux.`)) : null,
    points.length > 1 ? lineChart({ title: `Défi ${item.sprint_id}`, rows: points.map((event) => [event.time * 1000, event.value, event.hold]), series: [{ column: 1, name: "L'agent", color: "agent" }, { column: 2, name: "Acheter et garder", color: "hold" }], format: (amount) => `${number(amount, 3)} $`, day: clock }) : null,
    h("small", {}, "Un défi aussi court ne prouve rien : le hasard et les frais dominent. Les valeurs sont nettes des frais de vente."),
    item.lessons?.given.length ? h("p", {}, "Leçons données pour ce défi : ", h("span", { class: "muted" }, item.lessons.given.map((id) => `n° ${id}`).join(", "))) : null,
    ended ? null : stopSprint(item));
}

const signed = (value) => `${value > 0 ? "+" : ""}${number(value * 100, 2)} %`;

function stopSprint(item) {
  const button = h("button", { type: "button", disabled: item.stop_requested }, "Arrêter le défi");
  button.addEventListener("click", () => act(button, "sprint_stop", { sprint_id: item.sprint_id }, () => "Arrêt demandé. Le Bitcoin restant sera vendu."));
  return h("div", { class: "buttons" }, button);
}

function sprintNotes(item) {
  const notes = item.events.filter((event) => KINDS[event.kind]).reverse();
  return h("section", { class: "card" }, h("h2", {}, item.ended_at === null ? "Ce qu'il pense, en direct" : `Déroulé du défi n° ${item.sprint_id}`),
    item.result?.summary ? h("div", { class: "box" }, h("strong", {}, "Son bilan"), h("div", { class: "report" }, markdown(item.result.summary))) : null,
    item.result?.cost_usd ? h("small", {}, `Coût de l'IA : ${item.result.cost_usd < 0.01 ? "moins de 0,01 $" : money(item.result.cost_usd)}`) : null,
    notes.length === 0 ? h("p", { class: "muted" }, "Rien pour l'instant.") : h("div", {}, folded(`notes-${item.sprint_id}`, notes, 12, "Plus ancien", (event) => h("li", {},
      h("div", { class: "row" }, h("strong", {}, event.amount ? `${KINDS[event.kind]} pour ${money(event.amount)}` : KINDS[event.kind]), h("small", {}, new Date(event.time * 1000).toLocaleTimeString("fr-FR"))),
      h("p", { class: "prewrap" }, event.text)))));
}

function newSprint() {
  const field = (id, label, props) => { const input = h("input", { id, type: "number", required: true, ...props }); return { input, node: h("div", {}, h("label", { class: "title", for: id }, label), input) }; };
  const capital = field("s-capital", "Capital fictif, en dollars", { min: "6", max: "10000", step: "any", value: "10" });
  const goal = field("s-goal", "Objectif, en % de gain", { min: "0.1", max: "100", step: "any", value: "1" });
  const minutes = field("s-minutes", "Durée, en minutes", { min: "5", max: "120", step: "1", value: "60" });
  const budget = field("s-budget", "Budget d'IA maximal, en vrais dollars", { min: "0.1", max: "5", step: "any", value: "2" });
  const names = { haiku: "Haiku, le plus économique", sonnet: "Sonnet, équilibré", opus: "Opus, le plus poussé" };
  const model = h("select", { id: "s-model" }, sprints.models.map((name) => h("option", { value: name, selected: name === "sonnet" }, names[name] ?? name)));
  const confirm = h("div", { class: "box", hidden: true });
  const fields = h("fieldset", {}, capital.node, goal.node, minutes.node, h("div", {}, h("label", { class: "title", for: "s-model" }, "Modèle"), model), budget.node, h("div", { class: "buttons" }, h("button", { class: "main" }, "Préparer le défi")));
  const release = () => { confirm.hidden = true; fields.disabled = false; };
  return h("form", {
    onsubmit: (event) => {
      event.preventDefault();
      const send = h("button", { type: "button", class: "main" }, "Lancer");
      send.addEventListener("click", async () => {
        const body = { capital: capital.input.valueAsNumber, goal: goal.input.valueAsNumber / 100, minutes: minutes.input.valueAsNumber, budget: budget.input.valueAsNumber, model: model.value };
        chosen = null;
        if (!await act(send, "sprint_start", body, (made) => `Défi n° ${made.sprint_id} lancé pour ${made.minutes} minutes. Laissez l'ordinateur allumé.`)) release();
      });
      fields.disabled = true;
      confirm.hidden = false;
      confirm.replaceChildren(h("p", {}, `L'argent du défi est fictif, mais l'IA utilise votre compte Claude : ${money(budget.input.valueAsNumber)} au plus.`), h("div", { class: "buttons" }, send, h("button", { type: "button", onclick: release }, "Modifier")));
      send.focus();
    },
  }, fields, confirm);
}

/* ---------- leçons ---------- */

const REASONING = { good: "raisonnement jugé bon", bad: "raisonnement jugé mauvais", cannot_tell: "impossible à dire" };
const LESSONS = { testing: "À vérifier", confirmed: "Confirmée", rejected: "Rejetée", refused: "Refusée par vous" };
let refusing = null;

function lessonsView() {
  if (!sprints) return [h("section", { class: "card" }, h("p", { class: "muted" }, "Chargement…"))];
  const lessons = [...sprints.lessons].reverse();
  const reviews = [
    ...sprints.items.flatMap((item) => item.events.filter((event) => event.kind === "review").map((event) => ({ time: event.time * 1000, title: `Défi n° ${item.sprint_id}, ${item.model}`, text: event.text, reasoning: event.reasoning, lesson: event.lesson_id }))),
    ...[state.agent, state.learner].flatMap((account) => account?.decisions ?? []).filter((item) => item.review).map((item) => ({ time: item.recorded_at, title: `Décision du ${day(item.review.of)}`, text: item.review.text, reasoning: item.review.reasoning })),
  ].sort((a, b) => b.time - a.time);
  return [
    h("section", { class: "card" }, h("h2", {}, "Ce qu'il a appris"),
      h("p", { class: "muted" }, "Après un défi, l'agent peut proposer une leçon. Le moteur la donne à un défi sur deux, tiré au sort, puis compare. Une leçon confirmée est ensuite toujours donnée."),
      lessons.length === 0 ? h("p", {}, "Aucune leçon pour l'instant. Lancez un défi pour commencer.") : h("ul", { class: "list" }, lessons.map(lessonRow))),
    h("section", { class: "card" }, h("h2", {}, "Ses bilans"),
      reviews.length === 0 ? h("p", { class: "muted" }, "Aucun pour l'instant.") : folded("reviews", reviews, 6, "Bilans plus anciens", (item) => h("li", {},
        h("div", { class: "row" }, h("strong", {}, item.title), h("small", {}, moment(item.time))),
        h("p", { class: "prewrap" }, item.text),
        h("small", {}, `${REASONING[item.reasoning]}${item.lesson ? `, leçon n° ${item.lesson} proposée` : ""}`)))),
  ];
}

function lessonRow(item) {
  const amount = (value) => value === null ? "–" : item.unit === "minutes" ? `${number(value, 1)} min` : `${number(value * 100, 2)} %`;
  const notes = {
    testing: `Testée sur ${plural(item.given, "défi")} avec et ${item.withheld} sans. Il en faut ${item.needed} de chaque.`,
    confirmed: "Elle améliore cette mesure. Cela ne veut pas dire qu'elle fait gagner de l'argent.",
    rejected: item.harmful ? "Elle dégrade le résultat face à « acheter et garder »." : "Aucun effet démontré : la différence peut venir du hasard.",
    refused: "Elle ne sera plus jamais donnée.",
  };
  const refuse = () => { refusing = item.lesson_id; draw(); };
  const send = (event) => act(event.currentTarget, "lesson_refuse", { lesson_id: item.lesson_id }, () => `Leçon n° ${item.lesson_id} refusée.`);
  return h("li", {},
    h("div", { class: "row" }, h("strong", {}, item.text), h("span", { class: `badge ${item.status}` }, LESSONS[item.status])),
    h("p", {}, notes[item.status]),
    item.given + item.withheld ? h("p", {}, `${item.label} : ${amount(item.with_lesson)} avec, ${amount(item.without_lesson)} sans.`) : h("p", {}, `Mesure suivie : ${item.label.toLowerCase()}.`),
    h("small", {}, `Leçon n° ${item.lesson_id}, tirée du défi n° ${item.sprint_id}, ${moment(item.created_at)}`),
    item.status === "refused" || item.status === "rejected" ? null : h("div", { class: "buttons" }, refusing === item.lesson_id
      ? [h("button", { type: "button", class: "main", onclick: send }, "Confirmer le refus"), h("button", { type: "button", onclick: () => { refusing = null; draw(); } }, "Annuler")]
      : h("button", { type: "button", onclick: refuse }, "Refuser cette leçon")));
}

/* ---------- marché ---------- */

function marketView() {
  const { market } = state;
  if (!market) return [h("section", { class: "card" }, h("h2", {}, "Marché"), h("p", { class: "muted" }, "Pas encore de données. Cliquez sur « Actualiser les prix ». Le premier chargement peut prendre une minute."))];
  const { today, lived_years: lived, history } = market;
  const [low, high] = today.drawdown_from_peak_between.map((value) => share(-value)).reverse();
  const first = history[0][1];
  const lasting = (year) => `${day(year.start)} au ${day(year.end)}`;
  const left = (value) => money(10 * (1 + value));
  return [
    h("div", { class: "columns" },
      h("section", { class: "card" }, h("h2", {}, `Bitcoin au ${day(today.as_of)}`),
        today.stale ? h("p", { class: "down" }, "Données anciennes : cliquez sur « Actualiser les prix ».") : null,
        h("dl", { class: "facts" }, fact("Tendance", TRENDS[today.trend]), fact("Volatilité", LEVELS[today.volatility_level]), fact("Sous son sommet", `${low} à ${high}`)),
        h("p", { class: "muted" }, "Aperçu volontairement grossier : la dernière année est dans le coffre, pour juger une stratégie sans tricher.")),
      lived && h("section", { class: "card" }, h("h2", {}, "10 $ gardés un an en Bitcoin"),
        h("dl", { class: "facts" }, fact("Pire année", left(lived.worst.return)), fact("Année du milieu", left(lived.median_return)), fact("Meilleure année", left(lived.best.return)), fact("Années en perte", share(lived.share_of_loss))),
        h("p", { class: "muted" }, `Pire : ${lasting(lived.worst)}. Meilleure : ${lasting(lived.best)}. L'avenir peut être pire : la limite basse est 0 $.`))),
    h("section", { class: "card" }, h("h2", {}, `10 $ placés le ${day(history[0][0])}, jusqu'au coffre`),
      lineChart({ title: "Valeur de 10 $ en Bitcoin", rows: history.map(([time, close]) => [time, 10 * close / first]), series: [{ column: 1, name: "Acheter et garder", color: "hold" }], format: money, day, log: true }),
      h("small", {}, "Échelle multiplicative : chaque ligne vaut plusieurs fois la précédente.")),
  ];
}

/* ---------- rapports ---------- */

let opened = null;

function reportsView() {
  const { reports } = state;
  if (reports.length === 0) return [h("section", { class: "card" }, h("h2", {}, "Rapports"), h("p", { class: "muted" }, "Aucun rapport. Dans Claude Code, demandez : « J'ai 10 dollars. Que penses-tu du Bitcoin en ce moment ? Fais-moi un rapport. »"))];
  const current = reports.find((item) => item.report_id === opened) ?? reports[0];
  return [h("section", { class: "card" }, h("h2", {}, "Rapports"),
    h("ul", { class: "list" }, reports.map((item) => h("li", {}, h("div", { class: "row" },
      h("div", {}, h("strong", {}, item.question), h("p", {}, item.decision), h("small", {}, moment(item.created_at))),
      h("button", { type: "button", "aria-pressed": String(item === current), onclick: () => { opened = item.report_id; draw(); } }, item === current ? "Ouvert" : "Lire")))))),
  h("article", { class: "card" }, h("div", { class: "report" }, markdown(current.text)))];
}

/** Sous-ensemble de Markdown produit par report.py. Tout est inséré comme du texte. */
function markdown(text) {
  const inline = (line) => line.split(/(\*\*.+?\*\*|`[^`]+`)/).map((part) =>
    part.startsWith("**") && part.length > 4 ? h("strong", {}, part.slice(2, -2)) : part.startsWith("`") && part.length > 2 ? h("code", {}, part.slice(1, -1)) : part);
  const nodes = [];
  const lines = text.split("\n");
  while (lines.length) {
    const line = lines.shift();
    const block = (prefix) => {
      const found = [line];
      while (lines[0]?.startsWith(prefix)) found.push(lines.shift());
      return found;
    };
    if (line.startsWith("## ")) nodes.push(h("h2", {}, line.slice(3)));
    else if (line.startsWith("# ")) nodes.push(h("h2", {}, line.slice(2)));
    else if (line.startsWith("- ")) nodes.push(h("ul", {}, block("- ").map((item) => h("li", {}, inline(item.slice(2))))));
    else if (line.startsWith("| ")) {
      const cells = block("|").map((row) => row.slice(1, -1).split("|").map((cell) => cell.trim()));
      nodes.push(table(cells[0], cells.slice(2)));
    } else if (line.trim()) nodes.push(h("p", {}, inline(line)));
  }
  return nodes;
}

/* ---------- affichage ---------- */

const VIEWS = { paper: paperView, sprint: sprintView, lessons: lessonsView, work: workView, market: marketView, reports: reportsView };

function draw() {
  document.getElementById("tabs").replaceChildren(...Object.entries(TABS).map(([name, label]) => h("button", {
    type: "button", "aria-current": name === tab ? "page" : null,
    onclick: () => { location.hash = name; },
  }, label)));
  if (state) swap(main, () => VIEWS[tab]().filter(Boolean));
}

/** Remplace le contenu sans perdre le champ en cours ni refermer ce que l'utilisateur a ouvert. */
function swap(node, build) {
  const focused = document.activeElement; // avant `build`, qui déplace le formulaire
  const open = new Set([...node.querySelectorAll("details[open][data-key]")].map((item) => item.dataset.key));
  node.replaceChildren(...build());
  for (const item of node.querySelectorAll("details[data-key]")) if (open.has(item.dataset.key)) item.open = true;
  if (focused !== document.activeElement && node.contains(focused)) focused.focus({ preventScroll: true });
}

async function refresh() {
  [state, sprints] = await Promise.all([api("state"), api("sprints")]);
  draw();
}

async function beat() {
  try {
    const before = pulse?.calls[0]?.id;
    const seen = String(pulse?.sprint);
    pulse = await api("pulse");
    if (pulse.version !== state?.version) await refresh();
    else if (tab === "work" && pulse.calls[0]?.id !== before) {
      const box = document.getElementById("calls");
      if (box) swap(box, calls);
    }
    else if ((tab === "sprint" || tab === "lessons") && String(pulse.sprint) !== seen) {
      sprints = await api("sprints");
      draw();
    }
    if (notice.dataset.lost) { delete notice.dataset.lost; say(""); }
  } catch (error) {
    notice.dataset.lost = "1";
    say(error instanceof TypeError ? "Interface fermée. Relancez : trader ui" : error.message, true);
  }
  setTimeout(beat, document.hidden ? 10_000 : 2_000);
}

addEventListener("hashchange", async () => { tab = TABS[location.hash.slice(1)] ? location.hash.slice(1) : "paper"; draw(); main.focus({ preventScroll: true }); if (tab === "sprint" || tab === "lessons") { sprints = await api("sprints").catch(() => sprints); draw(); } });
document.getElementById("sync").addEventListener("click", (event) => act(event.currentTarget, "sync", {}, ({ added }) => added ? `${plural(added, "bougie")} ajoutée${added > 1 ? "s" : ""}.` : "Prix déjà à jour. Une nouvelle bougie arrive chaque jour à minuit UTC."));
draw();
beat();
