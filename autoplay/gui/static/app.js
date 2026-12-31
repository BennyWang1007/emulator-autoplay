"use strict";
const $ = id => document.getElementById(id);
const STATUS = { idle: "待命", starting: "啟動中", running: "執行中", paused: "已暫停", stopping: "停止中" };
const FILTERS = { water: "水", fire: "火", earth: "木", light: "光", dark: "暗", god: "神", demon: "魔", human: "人",
  beast: "獸", dragon: "龍", elf: "妖", machine: "機械", heart: "心" };
const REASONS = { "The bag is full": "背包滿了，請先整理", "The team died": "隊伍戰死，請自行決定是否復活",
  "No skill ready": "沒有可用的技能，請接手操作" };
// setup.games: what can run; game: the one on the page; profile: what is chosen in it
let setup = { games: [] }, game = null, profile = null, state = { status: "idle" };
let logId = 0, frame = -1, shownAlert = "", noted = "";

function make(tag, text, className) {
  const element = document.createElement(tag);
  if (text !== undefined) element.textContent = text;
  if (className) element.className = className;
  return element;
}

async function api(path, body) {
  const response = await fetch("/api/" + path, body === undefined ? {} :
    { method: "POST", headers: { "Content-Type": "application/json", "X-Autoplay": "1" }, body: JSON.stringify(body) });
  if (!response.ok) throw new Error(await response.text());
  return response.json();
}

function showAlert(text, details = []) {
  shownAlert = text;
  $("alert").replaceChildren(make("strong", text));
  if (details.length) {
    const list = make("ul");
    list.append(...details.map(detail => make("li", detail)));
    $("alert").append(list);
  }
  $("alert").hidden = !text;
}

// Runs a button and shows what went wrong, if anything
const press = action => async () => {
  try { showAlert(""); await action(); await refresh(); } catch (error) { showAlert(error.message); }
};

function clock(seconds) {
  const s = Math.round(seconds), m = Math.floor(s / 60);
  return m < 60 ? `${m}:${String(s % 60).padStart(2, "0")}` : `${Math.floor(m / 60)} 時 ${m % 60} 分`;
}

function icon(name) {
  const image = make("img", undefined, "icon");
  image.alt = "";
  image.src = `/api/cards/${profile.cards[name]}.png`;
  image.onerror = () => { image.style.visibility = "hidden"; };
  return image;
}

function describeSkill(skill) {
  if (skill.move.length) return "轉珠，結束回合";
  const parts = [];
  if (skill.choose) parts.push({ top: "選上", middle: "選中", bottom: "選下" }[skill.choose]);
  if (skill.toggle) parts.push("開關型");
  if (skill.tap_runes.length) parts.push(`點 ${skill.tap_runes.length} 顆符石`);
  if (skill.element_circle.length) parts.push("法陣：" + skill.element_circle.map(rune => FILTERS[rune]).join(""));
  if (skill.taps.length) parts.push(`點 ${skill.taps.length} 個位置`);
  return parts.join("，") || "直接發動";
}

const findGame = key => setup.games.find(other => other.key === key);

async function showGame(key) {
  game = findGame(key);
  $("title").textContent = game.label;
  $("choice_label").textContent = game.choice_label;
  $("max_plays").min = game.min_plays;
  $("level_row").hidden = !game.levels;
  $("level_label").textContent = game.level_label;
  if (game.levels) [$("level").min, $("level").max] = game.levels;
  $("profile").replaceChildren(...game.choices.map(name => make("option", name)));
  $("stages").replaceChildren(...Object.entries(game.stages).map(([stage, label]) => {
    const item = make("li", label);
    item.dataset.stage = stage;
    return item;
  }));
  $("hint").textContent = game.hint;
  $("plays_label").textContent = game.min_plays ? "場數上限" : "場數（0＝不限）";
  $("options").hidden = !Object.keys(game.options).length;
  $("options").replaceChildren(make("legend", game.options_label), ...Object.entries(game.options).map(([name, label]) => {
    const row = make("label", undefined, "check"), box = make("input");
    box.type = "checkbox";
    box.name = name;
    box.onchange = sendLimits;
    row.append(box, " " + label);
    return row;
  }));
  document.querySelectorAll(".potions").forEach(element => { element.hidden = !game.has_potions; });
  document.querySelectorAll(".tos").forEach(element => { element.hidden = game.key !== "tos"; });
  [...$("games").children].forEach(button => {
    if (button.dataset.game === key) button.setAttribute("aria-current", "page");
    else button.removeAttribute("aria-current");
  });
  if (state.game === key && state.profile) $("profile").value = state.profile;
  await showProfile();
  if (state.status !== "idle") showLimits(state);
  showState();
}

function showLimits(values) {
  $("max_plays").value = values.max_plays;
  $("max_potions").value = values.max_potions ?? 0;
  if (values.level != null) $("level").value = values.level;
  for (const box of $("options").querySelectorAll("input")) box.checked = (values.options || values)[box.name];
}

async function showProfile() {
  profile = await api(`games/${game.key}/${encodeURIComponent($("profile").value)}`);
  if (state.status === "idle") showLimits(profile);
  if (game.key === "tos") showTeam();
}

function showTeam() {
  $("skills").replaceChildren(...profile.skills.map((skill, index) => {
    const item = make("li");
    item.append(make("span", index + 1));
    if (skill.card) item.append(icon(skill.card));
    const copies = profile.skills.some(other => other.card === skill.card && other.copy > 1);
    item.append(make("span", (skill.card || "空轉") + (copies ? `（第 ${skill.copy} 張）` : "")), make("small", describeSkill(skill)));
    return item;
  }));
  if (!profile.skills.length)
    $("skills").append(make("li", profile.rune_move.length ? "不開技能，每回合轉一次珠" : "沒有設定技能"));
  const rows = [["隊長", profile.leader], ["戰友", profile.coleader], ["解除束縛", profile.unlock && profile.unlock.card]];
  $("team").replaceChildren(...rows.filter(([title, name]) => name || title === "隊長").map(([title, name]) => {
    const row = make("div");
    row.append(make("span", title));
    if (name) row.append(icon(name));
    row.append(name || "不檢查");
    return row;
  }));
  if (profile.coleader_filter.length) {
    const row = make("div");
    row.append(make("span", "戰友篩選"), profile.coleader_filter.map(name => FILTERS[name]).join("、"));
    $("team").append(row);
  }
}

function drawBoxes() {
  const width = $("frame").naturalWidth || 900, height = $("frame").naturalHeight || 1600;
  $("overlay").hidden = !$("boxes").checked;
  $("overlay").replaceChildren(...(state.matches || []).map(match => {
    const box = make("div");
    box.style.cssText = `left:${match.x / width * 100}%;top:${match.y / height * 100}%;` +
      `width:${match.width / width * 100}%;height:${match.height / height * 100}%`;
    box.classList.toggle("low", match.y < 60);
    box.classList.toggle("right", match.x > width / 2);
    box.append(make("span", `${match.name} ${match.score.toFixed(2)}`));
    return box;
  }));
}

// The program lists them as "leader X", "co-leader X", "X at position 3" or "X (0 of 1)"
function describeMissing(text) {
  let match = text.match(/^(co-)?leader (.+)$/);
  if (match) return `${match[1] ? "戰友" : "隊長"}：${match[2]}`;
  match = text.match(/^(.+) at position (\d+)$/);
  if (match) return `第 ${Number(match[2]) + 1} 格：${match[1]}`;
  match = text.match(/^(.+) \((\d+) of (\d+)\)$/);
  return match ? `隊員：${match[1]}（要 ${match[3]} 張，只有 ${match[2]} 張）` : text;
}

function showState() {
  // What the last run of another game did stays off the page of this one
  const active = state.status !== "idle", mine = game && state.game === game.key;
  const rule = mine && game.rules[state.rule], history = mine ? state.history : [];
  [...$("games").children].forEach(button => { button.disabled = active; });
  $("locked").hidden = !active;
  $("status").textContent = STATUS[state.status];
  $("status").className = "status " + state.status;
  $("start").hidden = active;
  $("stop").hidden = !active;
  $("pause").hidden = !["running", "paused"].includes(state.status);
  $("pause").textContent = state.status === "paused" ? "繼續" : "暫停";
  $("profile").disabled = $("level").disabled = $("device").disabled = active;
  $("capture").hidden = active;

  const times = history.map(play => play.seconds), known = mine && (state.elapsed || active);
  const average = times.length ? times.reduce((a, b) => a + b) / times.length : 0;
  $("plays").textContent = known ? state.plays + (state.max_plays ? ` / ${state.max_plays}` : "") : "–";
  $("potions").textContent = known ? `${state.potions} / ${state.max_potions}` : "–";
  $("average").textContent = average ? clock(average) : "–";
  $("remaining").textContent = !active || !mine ? "–" : !state.max_plays ? "到沒體力" :
    average ? clock(average * Math.max(0, state.max_plays - state.plays)) : "–";

  [...$("stages").children].forEach(item => item.classList.toggle("now", active && item.dataset.stage === state.stage));
  $("rule").textContent = rule ? rule.label : mine && state.rule || "–";
  if (mine && profile && profile.skills && profile.skills.length)
    [...$("skills").children].forEach((item, index) => item.classList.toggle("now", active && state.profile === profile.name && index === state.skill));
  $("history").replaceChildren(...(history.length ? history.map(play =>
    make("li", `${play.play}. ${clock(play.seconds)}${play.lost ? " 失敗" : ""}`, play.lost ? "lost" : "")) : [make("li", "還沒有完成的場次")]));

  $("report").textContent = mine && state.report ? "已存到 " + state.report : "";

  const reason = state.needs_user && `需要你處理：${REASONS[state.needs_user] || state.needs_user}。處理完按「繼續」。`;
  const stops = Object.entries((findGame(state.game) || { stops: {} }).stops);
  const stop = stops.find(([start]) => (state.stop_reason || "").startsWith(start));
  const message = reason || state.error || (stop ? stop[1] : "");
  // Once is enough: the page asks twice a second, and a message of a button must stay readable
  if (message && message !== noted) {
    showAlert(message, (state.missing || []).map(describeMissing));   // an older program does not send it
    $("alert").scrollIntoView({ block: "nearest" });
  }
  else if (!message && noted && shownAlert === noted) showAlert("");
  if (message && message !== noted && window.Notification && Notification.permission === "granted")
    new Notification("autoplay", { body: message });
  noted = message;
  document.title = (message ? "需要處理 · " : active ? `${state.plays}${state.max_plays ? "/" + state.max_plays : ""} · ` : "") + "autoplay";
}

function addLog(lines, rules) {
  const log = $("log"), atEnd = log.scrollTop + log.clientHeight >= log.scrollHeight - 30;
  for (const line of lines) {
    const row = make("div", undefined, line.level), last = log.lastElementChild, key = line.name + line.level + line.message;
    if (last && last.dataset.key === key) {     // the same message again: count it
      last.dataset.count = Number(last.dataset.count) + 1;
      last.lastElementChild.textContent = ` (x${last.dataset.count})`;
      continue;
    }
    row.dataset.key = key;
    row.dataset.count = 1;
    const rule = line.name === "runner" && rules[line.message];
    row.append(make("time", line.time), ` [${line.name}] ${rule ? rule.label : line.message}`, make("span", ""));
    log.append(row);
  }
  while (log.children.length > 500) log.firstElementChild.remove();
  if (atEnd) log.scrollTop = log.scrollHeight;
}

async function refresh() {
  const next = await api("state?log=" + logId);
  if (next.log_id < logId) logId = 0;       // the program was started again
  else {
    addLog(next.log.filter(line => line.id > logId), (findGame(next.game) || { rules: {} }).rules);
    logId = next.log_id;
  }
  state = next;
  showState();
  if (state.frame && state.frame !== frame) {
    frame = state.frame;
    $("frame").src = "/api/frame.jpg?" + frame;
  }
}

async function poll() {
  try { await refresh(); } catch {
    $("status").textContent = "連不到程式";
    $("status").className = "status offline";
  }
  setTimeout(poll, 500);
}

function limits() {
  const ids = game.has_potions ? ["max_plays", "max_potions"] : ["max_plays"];
  for (const id of ids)
    if (!$(id).reportValidity() || $(id).value === "") throw new Error("請填入" + (game.has_potions ? "場數與藥水上限" : "場數上限"));
  const options = Object.fromEntries([...$("options").querySelectorAll("input")].map(box => [box.name, box.checked]));
  return { ...Object.fromEntries(ids.map(id => [id, Number($(id).value)])), options };
}

// It cannot be changed while the program runs
function chosenLevel() {
  if (!game.levels) return {};
  if (!$("level").reportValidity()) throw new Error(`${game.level_label}要填 ${game.levels[0]} 到 ${game.levels[1]}`);
  return { level: Number($("level").value) };
}

const sendLimits = press(async () => { if (state.status !== "idle") await api("limits", limits()); });

$("start").onclick = press(() => api("start", { game: game.key, profile: $("profile").value, device: $("device").value, ...chosenLevel(), ...limits() }));
$("pause").onclick = press(() => api(state.status === "paused" ? "resume" : "pause", {}));
$("stop").onclick = press(() => api("stop", {}));
$("capture").onclick = press(() => api("capture", { device: $("device").value }));
$("save").onclick = press(async () => { $("saved").textContent = "已存到 " + (await api("screenshot", {})).path; });
$("max_plays").onchange = $("max_potions").onchange = sendLimits;
$("profile").onchange = press(showProfile);
$("boxes").onchange = drawBoxes;
$("menu").onclick = () => $("drawer").showModal();      // Esc closes it
$("close").onclick = () => $("drawer").close();
$("drawer").onclick = event => {        // outside of it
  if (event.target === $("drawer") && event.clientX > $("drawer").getBoundingClientRect().right) $("drawer").close();
};
$("frame").onload = () => { $("frame").hidden = false; drawBoxes(); };
$("notify").hidden = !window.Notification || Notification.permission !== "default";
$("notify").onclick = async () => { await Notification.requestPermission(); $("notify").hidden = true; };

(async () => {
  try {
    setup = await api("setup");
    state = await api("state");
    $("device").replaceChildren(...(setup.devices.length ? setup.devices.map(name => make("option", name)) : [new Option("沒有裝置", "")]));
    $("games").replaceChildren(...setup.games.map(({ key, label }) => {
      const button = make("button", label);
      button.dataset.game = key;
      button.onclick = press(async () => { $("drawer").close(); await showGame(key); });
      return button;
    }));
    await showGame(state.game || setup.games[0].key);
    if (state.game) showLimits(state);
  } catch (error) { showAlert("無法載入：" + error.message); }
  poll();
})();
