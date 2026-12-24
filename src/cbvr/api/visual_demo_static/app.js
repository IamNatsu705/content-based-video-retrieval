"use strict";

const $ = (id) => document.getElementById(id);
const SCENARIOS = {
  raw_design: {title: "Khoảng cách thô", sub: "Thiết kế ban đầu", note: "Tổng khoảng cách RMS đã z-score theo chiều, trọng số 1:1:1:1:0,5:1. Điểm thấp hơn xếp trước."},
  normalized_equal: {title: "Chuẩn hóa · đều", sub: "A–F cùng trọng số", note: "Mỗi nhóm đổi thành s = 2^(-d/m), rồi lấy trung bình sáu điểm. Điểm cao hơn xếp trước."},
  normalized_semantic: {title: "Chuẩn hóa · ý nghĩa", sub: "Đề xuất A–F", note: "Sáu điểm nhóm được nhân trọng số A 0,16 · B 0,32 · C 0,16 · D 0,24 · E 0,04 · F 0,08. Điểm cao hơn xếp trước."},
  normalized_reliability: {title: "Chuẩn hóa · độ tin cậy", sub: "Prior × chất lượng", note: "Trọng số ý nghĩa được điều chỉnh theo tỷ lệ phép đo hợp lệ của gallery trong từng fold. Điểm cao hơn xếp trước."}
};
const GROUPS = ["a", "b", "c", "d", "e", "f"];
const REVIEW_KEY = "cbvr-visual-reviews-v1";
let storedReviews = {};
try { storedReviews = JSON.parse(localStorage.getItem(REVIEW_KEY) || "{}"); } catch { storedReviews = {}; }
const state = {queries: [], selected: null, payload: null, scenario: "normalized_semantic", reveal: false, requestId: 0, reviews: storedReviews};

function nameOf(path) {
  const stem = path.split("/").pop().replace(".mp4", "");
  const match = stem.match(/^(person\d+)_.+_(d\d+)$/);
  return match ? `${match[1]} · ${match[2]}` : stem;
}
function fmt(value, digits = 3) { return typeof value === "number" && Number.isFinite(value) ? value.toFixed(digits) : "—"; }
function videoUrl(path) { return `/api/video?${new URLSearchParams({path})}`; }
function make(tag, className, content) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (content !== undefined) element.textContent = content;
  return element;
}
function filteredQueries() {
  const q = $("search").value.toLowerCase().trim();
  const action = $("action-filter").value;
  const person = $("person-filter").value;
  const servedOnly = $("served-only").checked;
  return state.queries.filter(item =>
    (!q || item.path.toLowerCase().includes(q)) &&
    (!action || item.label === action) &&
    (!person || String(item.person) === person) &&
    (!servedOnly || item.served));
}
function renderList() {
  const filtered = filteredQueries();
  $("query-count").textContent = `${filtered.length} / ${state.queries.length}`;
  const list = $("query-list");
  list.replaceChildren();
  for (const item of filtered) {
    const button = make("button", `query-item${item.path === state.selected ? " active" : ""}${item.served ? "" : " unserved"}`);
    button.type = "button";
    button.setAttribute("role", "option");
    button.setAttribute("aria-selected", String(item.path === state.selected));
    button.title = nameOf(item.path);
    button.append(make("span", "file", nameOf(item.path)));
    const sub = make("span", "sub");
    const left = make("span");
    left.append(make("i", "dot"), document.createTextNode(item.served ? "Đủ 6 nhóm" : "Thiếu dữ liệu"));
    sub.append(left, make("span", "P" + String(item.person).padStart(2, "0")));
    button.append(sub);
    button.addEventListener("click", () => selectQuery(item.path));
    list.append(button);
  }
  if (!filtered.length) list.append(make("p", "list-empty", "Không có truy vấn khớp bộ lọc."));
}
function renderTabs() {
  const host = $("scenario-tabs");
  host.replaceChildren();
  for (const [key, config] of Object.entries(SCENARIOS)) {
    const button = make("button", `scenario-tab${key === state.scenario ? " active" : ""}`);
    button.type = "button";
    button.setAttribute("aria-pressed", String(key === state.scenario));
    button.append(make("strong", "", config.title), make("small", "", config.sub));
    button.addEventListener("click", () => { state.scenario = key; renderTabs(); renderWorkspace(); });
    host.append(button);
  }
  $("scenario-note").textContent = SCENARIOS[state.scenario].note;
}
function renderQuality(row) {
  const host = $("query-quality");
  host.replaceChildren();
  for (const group of GROUPS) {
    const quality = row.query_quality[group];
    const pill = make("span", `quality-pill${quality.usable ? "" : " bad"}`, `${group.toUpperCase()} ${quality.valid_active_dimensions}/${quality.active_dimensions} chiều`);
    pill.title = `${quality.observations} quan sát · ${fmt(quality.observation_ratio, 2)} tỷ lệ quan sát · ${quality.usable ? "đủ dùng" : "không đủ dùng"}`;
    host.append(pill);
  }
}
function createDetails(hit, weights, raw) {
  const details = make("details");
  details.append(make("summary", "", "Xem 6 nhóm đặc trưng và phép tính"));
  details.append(make("p", "detail-intro", raw ? "d: khoảng cách từng nhóm; u = d / trung vị; s = 2⁻ᵘ chỉ để đối chiếu. Tổng điểm dùng Σ(w × d)." : "d: khoảng cách từng nhóm; u = d / trung vị gallery; s = 2⁻ᵘ; tổng điểm dùng Σ(w × s)."));
  const wrap = make("div", "table-wrap");
  const table = make("table", "detail-table");
  const header = make("tr");
  for (const label of ["Nhóm", "d", "u", "s", "w", raw ? "w·d" : "w·s", "chung"]) header.append(make("th", "", label));
  table.append(header);
  for (const group of GROUPS) {
    const tr = make("tr");
    const cells = [group.toUpperCase(), fmt(hit.raw_distances[group]), fmt(hit.normalized_distances[group]), fmt(hit.group_similarities[group]), fmt(weights[group], 2), fmt(hit.weighted_contributions[group]), `${fmt(100 * hit.common_dimension_fraction[group], 0)}%`];
    for (const cell of cells) tr.append(make("td", "", cell));
    table.append(tr);
  }
  wrap.append(table);
  details.append(wrap);
  return details;
}
function reviewKey(queryPath, hitPath) { return `${queryPath}|${hitPath}`; }
function updateReviewCount() {
  const count = Object.keys(state.reviews).length;
  $("review-count").textContent = `${count} cặp đã đánh giá`;
  $("export-reviews").disabled = count === 0;
}
function createRating(hit, index, row) {
  const host = make("div", "rating");
  host.setAttribute("aria-label", "Nhận xét bằng mắt");
  const key = reviewKey(row.path, hit.path);
  for (const [value, label] of [["similar", "Tương tự"], ["different", "Khác"], ["unsure", "Chưa chắc"]]) {
    const button = make("button", state.reviews[key]?.rating === value ? "selected" : "", label);
    button.type = "button";
    button.setAttribute("aria-pressed", String(state.reviews[key]?.rating === value));
    button.addEventListener("click", () => {
      if (state.reviews[key]?.rating === value) delete state.reviews[key];
      else state.reviews[key] = {query: row.path, result: hit.path, rating: value, scenario_at_review: state.scenario, rank_at_review: index + 1, reviewed_at: new Date().toISOString()};
      try { localStorage.setItem(REVIEW_KEY, JSON.stringify(state.reviews)); } catch { /* Chức năng xuất JSON vẫn khả dụng. */ }
      for (const peer of host.querySelectorAll("button")) {
        const selected = !!state.reviews[key] && peer.textContent === ({similar: "Tương tự", different: "Khác", unsure: "Chưa chắc"})[state.reviews[key].rating];
        peer.classList.toggle("selected", selected);
        peer.setAttribute("aria-pressed", String(selected));
      }
      updateReviewCount();
    });
    host.append(button);
  }
  return host;
}
function createResult(hit, index, row, weights) {
  const card = make("article", "result-card");
  const video = make("video");
  video.controls = true;
  video.loop = true;
  video.muted = true;
  video.playsInline = true;
  video.preload = "metadata";
  video.src = videoUrl(hit.path);
  const body = make("div", "result-body");
  const topline = make("div", "result-topline");
  const title = make("div", "result-title");
  title.append(make("span", "rank-badge", String(index + 1)), make("strong", "", nameOf(hit.path)));
  topline.append(title, make("span", "score", fmt(hit.score, 4)));
  body.append(topline);
  const meta = make("div", "result-meta");
  meta.append(make("span", "", `Support ${fmt(100 * hit.support, 0)}%`), make("span", "", `Người ${String(hit.person).padStart(2, "0")}`));
  const correct = hit.label === row.label;
  meta.append(make("span", `true-label${correct ? "" : " wrong"}`, `${hit.label} · ${correct ? "đúng" : "khác nhãn"}`));
  body.append(meta, createRating(hit, index, row), createDetails(hit, weights, state.scenario === "raw_design"));
  card.append(video, body);
  return card;
}
function renderWorkspace() {
  if (!state.payload) return;
  const row = state.payload.rows[state.scenario];
  const query = state.queries.find(item => item.path === state.selected);
  $("workspace").hidden = false;
  $("status").textContent = "";
  $("query-name").textContent = nameOf(row.path);
  $("query-meta").textContent = `Người ${String(row.person).padStart(2, "0")} · fold ${row.fold + 1}/5 · ${row.eligible_candidates} ứng viên đủ điều kiện${state.reveal ? ` · nhãn ${row.label}` : ""}`;
  $("query-position").textContent = `Truy vấn ${state.queries.findIndex(item => item.path === state.selected) + 1} / ${state.queries.length}`;
  const queryVideo = $("query-video");
  if (queryVideo.dataset.path !== row.path) { queryVideo.src = videoUrl(row.path); queryVideo.dataset.path = row.path; }
  renderQuality(row);
  $("score-direction").textContent = state.scenario === "raw_design" ? "↓ Khoảng cách thấp hơn tốt hơn" : "↑ Điểm cao hơn tốt hơn";
  const results = $("results");
  results.replaceChildren();
  if (!row.served) {
    const empty = make("div", "empty-state");
    empty.append(make("strong", "", "Không thể xếp hạng với đủ sáu nhóm"));
    empty.append(document.createTextNode("Truy vấn này thiếu phép đo hợp lệ ở ít nhất một nhóm A–F. Xem các ô chất lượng bên video truy vấn; log ghi lý do: " + row.reason + "."));
    results.append(empty);
    return;
  }
  const weights = state.payload.profile.weights[state.scenario];
  row.top5.forEach((hit, index) => results.append(createResult(hit, index, row, weights)));
}
async function selectQuery(path) {
  state.selected = path;
  const requestId = ++state.requestId;
  $("status").textContent = "Đang đọc kết quả truy vấn…";
  $("workspace").hidden = true;
  renderList();
  try {
    const response = await fetch(`/api/query?${new URLSearchParams({path})}`);
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const payload = await response.json();
    if (requestId !== state.requestId) return;
    state.payload = payload;
    history.replaceState(null, "", `?${new URLSearchParams({path})}`);
    renderWorkspace();
  } catch (error) {
    if (requestId === state.requestId) $("status").textContent = `Không đọc được log: ${error.message}`;
  }
}
async function init() {
  try {
    const response = await fetch("/api/queries");
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    state.queries = (await response.json()).queries;
    for (const label of [...new Set(state.queries.map(item => item.label))].sort()) $("action-filter").append(make("option", "", label));
    for (const person of [...new Set(state.queries.map(item => item.person))].sort((a, b) => a - b)) {
      const option = make("option", "", `Người ${String(person).padStart(2, "0")}`);
      option.value = String(person);
      $("person-filter").append(option);
    }
    for (const id of ["search", "action-filter", "person-filter", "served-only"]) $(id).addEventListener(id === "search" ? "input" : "change", renderList);
    $("random-query").addEventListener("click", () => { const pool = filteredQueries(); if (pool.length) selectQuery(pool[Math.floor(Math.random() * pool.length)].path); });
    $("reveal-labels").addEventListener("click", () => {
      state.reveal = !state.reveal;
      $("reveal-labels").setAttribute("aria-pressed", String(state.reveal));
      $("reveal-labels").textContent = state.reveal ? "Ẩn nhãn thật" : "Hiện nhãn thật";
      document.body.classList.toggle("labels-shown", state.reveal);
      if (state.payload) {
        const row = state.payload.rows[state.scenario];
        $("query-meta").textContent = `Người ${String(row.person).padStart(2, "0")} · fold ${row.fold + 1}/5 · ${row.eligible_candidates} ứng viên đủ điều kiện${state.reveal ? ` · nhãn ${row.label}` : ""}`;
      }
    });
    $("export-reviews").addEventListener("click", () => {
      const blob = new Blob([JSON.stringify({source: "CBVR visual demo", exported_at: new Date().toISOString(), reviews: Object.values(state.reviews)}, null, 2)], {type: "application/json"});
      const link = document.createElement("a");
      link.href = URL.createObjectURL(blob);
      link.download = `cbvr-visual-reviews-${new Date().toISOString().slice(0, 10)}.json`;
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 1000);
    });
    updateReviewCount();
    renderTabs();
    renderList();
    const requested = new URLSearchParams(location.search).get("path");
    const first = state.queries.find(item => item.path === requested) || state.queries.find(item => item.served);
    if (first) selectQuery(first.path);
  } catch (error) { $("status").textContent = `Không tải được ứng dụng: ${error.message}`; }
}
init();
