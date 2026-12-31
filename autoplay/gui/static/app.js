"use strict";
const $ = id => document.getElementById(id);
const STATUS = { idle: "待命", starting: "啟動中", running: "執行中", paused: "已暫停", stopping: "停止中" };
const FILTERS = { water: "水", fire: "火", earth: "木", light: "光", dark: "暗", god: "神", demon: "魔", human: "人",
  beast: "獸", dragon: "龍", elf: "妖", machine: "機械", heart: "心" };
const REASONS = { "The bag is full": "背包滿了，請先整理", "The team died": "隊伍戰死，請自行決定是否復活",
  "No skill ready": "沒有可用的技能，請接手操作" };
// Reaching the number of plays is how a run should end, so that needs no message
const STOPS = { "wrong team": "隊伍不符，已停止，沒有進關。請在遊戲裡換好隊伍，再按「開始」。",
  "reached max potions": "藥水用到上限，已停止。", "co-leader not found": "找不到指定的戰友，已停止。" };
let setup = { rules: {}, stages: {} }, profile = null, state = { status: "idle" };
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

async function showProfile() {
  profile = await api("profiles/" + encodeURIComponent($("profile").value));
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
  if (state.status === "idle") {
    $("max_plays").value = profile.max_plays;
    $("max_potions").value = profile.max_potions;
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
  const active = state.status !== "idle", rule = setup.rules[state.rule];
  $("status").textContent = STATUS[state.status];
  $("status").className = "status " + state.status;
  $("start").hidden = active;
  $("stop").hidden = !active;
  $("pause").hidden = !["running", "paused"].includes(state.status);
  $("pause").textContent = state.status === "paused" ? "繼續" : "暫停";
  $("profile").disabled = $("device").disabled = active;
  $("capture").hidden = active;

  const times = state.history.map(play => play.seconds), known = state.elapsed || active;
  const average = times.length ? times.reduce((a, b) => a + b) / times.length : 0;
  $("plays").textContent = known ? `${state.plays} / ${state.max_plays}` : "–";
  $("potions").textContent = known ? `${state.potions} / ${state.max_potions}` : "–";
  $("average").textContent = average ? clock(average) : "–";
  $("remaining").textContent = average && active ? clock(average * Math.max(0, state.max_plays - state.plays)) : "–";

  [...$("stages").children].forEach(item => item.classList.toggle("now", active && item.dataset.stage === state.stage));
  $("rule").textContent = rule ? rule.label : state.rule || "–";
  if (profile && profile.skills.length)
    [...$("skills").children].forEach((item, index) => item.classList.toggle("now", active && state.profile === profile.name && index === state.skill));
  $("history").replaceChildren(...(state.history.length ? state.history.map(play =>
    make("li", `${play.play}. ${clock(play.seconds)}${play.lost ? " 失敗" : ""}`, play.lost ? "lost" : "")) : [make("li", "還沒有完成的場次")]));

  $("report").textContent = state.report ? "已存到 " + state.report : "每打完一場會自動存檔";

  const reason = state.needs_user && `需要你處理：${REASONS[state.needs_user] || state.needs_user}。處理完按「繼續」。`;
  const message = reason || state.error || STOPS[state.stop_reason] || "";
  // Once is enough: the page asks twice a second, and a message of a button must stay readable
  if (message && message !== noted) {
    showAlert(message, (state.missing || []).map(describeMissing));   // an older program does not send it
    $("alert").scrollIntoView({ block: "nearest" });
  }
  else if (!message && noted && shownAlert === noted) showAlert("");
  if (message && message !== noted && window.Notification && Notification.permission === "granted")
    new Notification("autoplay", { body: message });
  noted = message;
  document.title = (message ? "需要處理 · " : active ? `${state.plays}/${state.max_plays} · ` : "") + "autoplay";
}

function addLog(lines) {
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
    const rule = line.name === "runner" && setup.rules[line.message];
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
    addLog(next.log.filter(line => line.id > logId));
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
  for (const id of ["max_plays", "max_potions"])
    if (!$(id).reportValidity() || $(id).value === "") throw new Error("請填入場數與藥水上限");
  return { max_plays: Number($("max_plays").value), max_potions: Number($("max_potions").value) };
}

$("start").onclick = press(() => api("start", { profile: $("profile").value, device: $("device").value, ...limits() }));
$("pause").onclick = press(() => api(state.status === "paused" ? "resume" : "pause", {}));
$("stop").onclick = press(() => api("stop", {}));
$("capture").onclick = press(() => api("capture", { device: $("device").value }));
$("save").onclick = press(async () => { $("saved").textContent = "已存到 " + (await api("screenshot", {})).path; });
$("max_plays").onchange = $("max_potions").onchange = press(async () => { if (state.status !== "idle") await api("limits", limits()); });
$("profile").onchange = press(showProfile);
$("boxes").onchange = drawBoxes;
$("frame").onload = () => { $("frame").hidden = false; drawBoxes(); };
$("notify").hidden = !window.Notification || Notification.permission !== "default";
$("notify").onclick = async () => { await Notification.requestPermission(); $("notify").hidden = true; };

(async () => {
  try {
    setup = await api("setup");
    state = await api("state");
    $("device").replaceChildren(...(setup.devices.length ? setup.devices.map(name => make("option", name)) : [new Option("沒有裝置", "")]));
    $("profile").replaceChildren(...setup.profiles.map(name => make("option", name)));
    $("stages").replaceChildren(...Object.entries(setup.stages).map(([stage, label]) => {
      const item = make("li", label);
      item.dataset.stage = stage;
      return item;
    }));
    if (state.profile) {
      $("profile").value = state.profile;
      $("max_plays").value = state.max_plays;
      $("max_potions").value = state.max_potions;
    }
    await showProfile();
  } catch (error) { showAlert("無法載入：" + error.message); }
  poll();
})();
