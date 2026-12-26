"use strict";
const $ = (s) => document.querySelector(s);
const esc = (value) =>
  String(value ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const state = {
  projects: [],
  project: null,
  tab: "Overview",
  shot: null,
  filter: "all",
  busy: false,
  dirty: false,
  settingsDirty: new Set(),
  exports: [],
};
const tabs = [
  ["Overview", "프로젝트 개요"],
  ["Script", "시나리오"],
  ["Assets", "자산 라이브러리"],
  ["Shot Board", "샷 보드"],
  ["Generation", "생성 작업"],
  ["Review", "감독 리뷰"],
  ["Timeline", "타임라인"],
  ["Export", "내보내기"],
  ["Settings", "연결 설정"],
];
const labels = {
  planned: "계획",
  storyboard: "스토리보드",
  approved: "샷 승인",
  generating: "생성 중",
  review: "리뷰",
  final: "최종 승인",
  queued: "대기",
  running: "실행 중",
  awaiting_import: "가져오기 대기",
  succeeded: "완료",
  failed: "실패",
  cancelled: "취소",
  pass: "정상",
  warning: "확인 필요",
  fail: "읽기 실패",
};
const badge = (status) =>
  `<span class="badge ${esc(status)}">${esc(labels[status] || status)}</span>`;
const media = (id) => `/api/media/${encodeURIComponent(id)}`;
const purl = (suffix) =>
  `/api/projects/${state.project.project_id}${suffix || ""}`;
const shot = () =>
  state.project?.shots.find((s) => s.shot_id === state.shot) ||
  state.project?.shots[0];
let toastTimer;
let modalCleanup = null;
function disposeModal() {
  const cleanup = modalCleanup;
  modalCleanup = null;
  cleanup?.();
  $("#dialog").classList.remove("compare-dialog");
}
$("#dialog").addEventListener("close", () => {
  if (!$("#dialog").open) disposeModal();
});
function toast(message, error = false) {
  const el = $("#toast");
  el.textContent = message;
  el.className = error ? "error" : "";
  el.style.display = "block";
  clearTimeout(toastTimer);
  toastTimer = setTimeout(
    () => (el.style.display = "none"),
    error ? 12000 : 4500,
  );
}
function associateLabels(root) {
  root.querySelectorAll("label:not([for])").forEach((label) => {
    const input = label.nextElementSibling;
    if (input?.matches("input,textarea,select")) {
      input.id ||= "field-" + crypto.randomUUID();
      label.htmlFor = input.id;
    }
  });
}
function markDirty() {
  state.dirty = true;
  $("#save-state").textContent = "저장하지 않은 변경";
}
async function api(url, options = {}) {
  const opts = { ...options };
  if (opts.body && !(opts.body instanceof FormData)) {
    opts.headers = { "Content-Type": "application/json", ...opts.headers };
    opts.body = JSON.stringify(opts.body);
  }
  const r = await fetch(url, opts);
  if (!r.ok) {
    let detail;
    try {
      const b = await r.json();
      detail =
        typeof b.detail === "string" ? b.detail : JSON.stringify(b.detail);
    } catch {
      detail = await r.text();
    }
    throw Error(`${r.status}: ${detail}`);
  }
  return r.status === 204 ? null : r.json();
}
async function action(fn) {
  if (state.busy) return;
  state.busy = true;
  $("#save-state").textContent = "작업 중…";
  try {
    await fn();
  } catch (e) {
    toast(e.message, true);
  } finally {
    state.busy = false;
    $("#save-state").textContent = state.dirty
      ? "저장하지 않은 변경"
      : state.project
        ? `저장됨 · r${state.project.revision}`
        : "로컬 저장";
  }
}
async function listProjects() {
  state.projects = await api("/api/projects");
  $("#project-select").innerHTML =
    '<option value="">프로젝트 선택</option>' +
    state.projects
      .map(
        (p) => `<option value="${esc(p.project_id)}">${esc(p.title)}</option>`,
      )
      .join("");
  $("#project-select").value = state.project?.project_id || "";
}
async function loadProject(id) {
  state.project = await api(`/api/projects/${id}`);
  state.dirty = false;
  localStorage.setItem("p201-project", id);
  $("#project-select").value = id;
  render();
}
async function saveProject() {
  state.project = await api(purl(), { method: "PUT", body: state.project });
  state.dirty = false;
  render();
  await listProjects();
  toast("프로젝트를 저장했습니다");
}
function chooseTab(tab) {
  if (tab === state.tab) return;
  leaveDraft(async () => {
    state.tab = tab;
    render();
  });
}
function leaveDraft(next) {
  if (!state.dirty) {
    next();
    return;
  }
  modal(
    '<h2>저장하지 않은 변경이 있습니다.</h2><p class="muted small">화면에 남아 있는 내용을 저장한 후 이동할 수 있습니다. 변경을 버리고 이동하면 마지막 저장 상태로 돌아갑니다.</p><div class="dialog-actions"><button data-close>계속 편집</button><button id="discard-draft">변경을 버리고 이동</button></div>',
  );
  $("#discard-draft").onclick = async () => {
    let ready = false;
    await action(async () => {
      if (state.project) state.project = await api(purl());
      state.dirty = false;
      $("#dialog").close();
      ready = true;
    });
    if (ready) await next();
  };
}
function render() {
  $("#navigation").innerHTML = tabs
    .map(
      ([tab, label], i) =>
        `<button data-tab="${tab}" class="${state.tab === tab ? "active" : ""}"><span class="nav-index">${String(i + 1).padStart(2, "0")}</span>${label}</button>`,
    )
    .join("");
  $("#navigation")
    .querySelectorAll("button")
    .forEach((b) => (b.onclick = () => chooseTab(b.dataset.tab)));
  $("#project-name").textContent =
    state.project?.title.toUpperCase() || "P201 STUDIO";
  $("#save-state").textContent = state.dirty
    ? "저장하지 않은 변경"
    : state.project
      ? `저장됨 · r${state.project.revision}`
      : "로컬 저장";
  $("#footer-detail").textContent = state.project
    ? `${state.project.shots.length} SHOTS · ${state.project.timeline.fps} FPS · SCHEMA ${state.project.schema_version}`
    : "Creative direction stays with you.";
  if (!state.project && state.tab !== "Settings") {
    renderWelcome();
    return;
  }
  ({
    Overview: renderOverview,
    Script: renderScript,
    Assets: renderAssets,
    "Shot Board": renderBoard,
    Generation: renderGeneration,
    Review: renderReview,
    Timeline: renderTimeline,
    Export: renderExport,
    Settings: renderSettings,
  })[state.tab]();
  associateLabels($("#content"));
}
function page(eyebrow, title, subtitle, actions = "") {
  return `<div class="page-top"><div><div class="eyebrow">${eyebrow}</div><h1>${esc(title)}</h1><p class="muted small">${esc(subtitle)}</p></div><div class="actions">${actions}</div></div>`;
}
function bind(id, fn) {
  const el = $("#" + id);
  if (el) el.onclick = () => action(fn);
}
function modal(html, onSubmit) {
  disposeModal();
  if ($("#dialog").open) $("#dialog").close();
  $("#dialog-body").innerHTML =
    `<button class="dialog-close" aria-label="닫기">×</button>${html}`;
  $("#dialog").showModal();
  associateLabels($("#dialog"));
  const references = $('#dialog textarea[name="references"]');
  if (references && state.project) {
    references.insertAdjacentHTML(
      "beforebegin",
      referenceFields(JSON.parse(references.value)),
    );
    associateLabels($("#dialog"));
  }
  $("#dialog .dialog-close").onclick = () => $("#dialog").close();
  $("#dialog")
    .querySelectorAll("[data-close]")
    .forEach((b) => (b.onclick = () => $("#dialog").close()));
  if (onSubmit)
    $("#dialog form").onsubmit = (e) => {
      e.preventDefault();
      action(() => onSubmit(new FormData(e.target)));
    };
}
function newProject() {
  modal(
    '<h2>새 프로젝트</h2><p class="muted small">작품의 제작 데이터를 하나의 워크스페이스에 모읍니다.</p><form><label>프로젝트 이름</label><input name="title" required maxlength="200" autofocus><label>로그라인</label><textarea name="logline"></textarea><div class="dialog-actions"><button type="button" data-close>취소</button><button class="primary">프로젝트 만들기</button></div></form>',
    async (f) => {
      state.project = await api("/api/projects", {
        method: "POST",
        body: Object.fromEntries(f),
      });
      $("#dialog").close();
      await listProjects();
      render();
    },
  );
}
function renderWelcome() {
  $("#content").innerHTML =
    page(
      "P201 / PRODUCTION FRAMEWORK",
      "Your next world starts here.",
      "기획부터 생성, 감독의 선택, 편집까지 이어지는 제작 워크스페이스.",
    ) +
    `<div class="hero"><div class="eyebrow">ONE BEYOND.</div><h2>A studio for the worlds<br>you have yet to make.</h2><p>재사용할 캐릭터와 공간을 정의하고 샷을 설계하세요. 생성 모델이 바뀌어도 작품의 데이터와 제작 기록은 남습니다.</p><div class="actions"><button class="primary" id="welcome-new">새 프로젝트</button><button id="welcome-demo">OBLIVIATE 예제로 시작</button></div><span class="hero-number">201</span></div><div class="grid" style="margin-top:24px"><div class="panel"><div class="eyebrow">01 / DIRECT</div><h2>당신이 감독합니다.</h2><p class="muted small">샷의 목적과 레퍼런스를 정하고, 결과물을 비교한 뒤 최종 테이크를 선택하세요.</p></div><div class="panel"><div class="eyebrow">02 / KEEP</div><h2>제작 과정은 자산으로.</h2><p class="muted small">샷, 프롬프트, 시드, 생성 이력과 리뷰를 저장하고 ZIP으로 다른 컴퓨터에 옮기세요.</p></div></div>`;
  bind("welcome-new", async () => newProject());
  bind("welcome-demo", async () => {
    state.project = await api("/api/demo", { method: "POST" });
    await listProjects();
    render();
  });
}
function renderOverview() {
  const p = state.project,
    finals = p.shots.filter((s) => s.status === "final").length;
  $("#content").innerHTML =
    page(
      "PROJECT / OVERVIEW",
      p.title,
      p.logline || "기획을 작성하고 첫 샷을 만들어보세요.",
      '<button id="edit-project">프로젝트 편집</button>',
    ) +
    `<div class="hero"><div class="eyebrow">${esc(p.genre || "IN DEVELOPMENT")}</div><h2>${esc(p.title)}</h2><p>${esc(p.logline || "No logline yet.")}</p><span class="badge">DIRECTOR-LED PRODUCTION</span><span class="hero-number">${String(p.shots.length).padStart(2, "0")}</span></div><div class="stats"><div class="stat"><strong>${p.scenes.length}</strong><span>SCENES</span></div><div class="stat"><strong>${p.shots.length}</strong><span>SHOTS</span></div><div class="stat"><strong>${p.assets.length}</strong><span>ASSETS</span></div><div class="stat"><strong>${finals}<span style="display:inline"> / ${p.shots.length}</span></strong><span>APPROVED TAKES</span></div></div><div class="grid"><div class="panel"><h2>제작 흐름</h2><div class="step-list">${[
      ["01", "시나리오와 샷 설계", "Script", "장면의 의도를 구조화합니다."],
      ["02", "자산과 레퍼런스", "Assets", "동일한 캐릭터와 세계를 이어갑니다."],
      [
        "03",
        "생성하고 선택하기",
        "Shot Board",
        "승인된 샷의 후보를 비교합니다.",
      ],
      [
        "04",
        "편집과 인계",
        "Timeline",
        "테이크를 연결하고 타임라인을 내보냅니다.",
      ],
    ]
      .map(
        ([n, t, tab, d]) =>
          `<div class="step"><span class="step-num">${n}</span><div>${t}<p>${d}</p></div><button class="quiet" data-go="${tab}">↗</button></div>`,
      )
      .join(
        "",
      )}</div></div><div class="panel"><h2>제작 현황</h2><p class="muted small">승인된 테이크 ${finals} / ${p.shots.length} 샷</p><div class="progress-track"><div class="progress-fill" style="width:${p.shots.length ? (finals / p.shots.length) * 100 : 0}%"></div></div><div class="divider"></div><p class="small">${p.takes.length} 테이크 · ${p.runs.length} 생성 실행</p><p class="muted small">${p.world.era ? esc(p.world.era) + " · " : ""}${esc(p.world.setting || "세계관을 정의하세요.")}</p><div class="notice">Mock은 표시된 스토리보드 도형을 만듭니다. 실제 AI 영상 생성에는 ComfyUI와 모델 설치 또는 외부 결과물 가져오기가 필요합니다.</div><button id="history">버전 이력 / 복원</button></div></div>`;
  bind("edit-project", async () => editProject());
  bind("history", showHistory);
  $("#content")
    .querySelectorAll("[data-go]")
    .forEach((b) => (b.onclick = () => chooseTab(b.dataset.go)));
}
function editProject() {
  const p = state.project;
  modal(
    `<h2>프로젝트 설정</h2><form><label>제목</label><input name="title" value="${esc(p.title)}" required maxlength="200"><label>로그라인</label><textarea name="logline">${esc(p.logline)}</textarea><div class="fields"><div><label>장르</label><input name="genre" value="${esc(p.genre)}"></div><div><label>시대</label><input name="era" value="${esc(p.world.era)}"></div></div><label>세계관 / 공간</label><input name="setting" value="${esc(p.world.setting)}"><label>세계 규칙 (한 줄에 하나)</label><textarea name="rules">${esc(p.world.rules.join("\n"))}</textarea><label>프로젝트 스타일 (JSON)</label><textarea name="style" rows="7" class="code">${esc(JSON.stringify(p.style, null, 2))}</textarea><div class="dialog-actions"><button type="button" data-close>취소</button><button class="primary">저장</button></div></form>`,
    async (f) => {
      const draft = structuredClone(p);
      for (const k of ["title", "logline", "genre"]) draft[k] = f.get(k);
      draft.world = {
        era: f.get("era"),
        setting: f.get("setting"),
        rules: f.get("rules").split("\n").filter(Boolean),
      };
      draft.style = JSON.parse(f.get("style"));
      state.project = await api(purl(), { method: "PUT", body: draft });
      $("#dialog").close();
      await listProjects();
      render();
    },
  );
}
async function showHistory() {
  const history = await api(purl("/revisions"));
  modal(
    `<h2>버전 이력</h2><p class="muted small">복원도 새 버전으로 기록됩니다. 원본 이력은 보존됩니다.</p><div class="table-wrap"><table class="table"><tbody>${history.map((r) => `<tr><td>r${r.revision}</td><td>${esc(new Date(r.created_at).toLocaleString())}</td><td><button data-revision="${r.revision}" ${r.revision === state.project.revision ? "disabled" : ""}>복원</button></td></tr>`).join("")}</tbody></table></div>`,
  );
  $("#dialog")
    .querySelectorAll("[data-revision]")
    .forEach(
      (b) =>
        (b.onclick = () =>
          action(async () => {
            state.project = await api(purl(`/restore/${b.dataset.revision}`), {
              method: "POST",
              body: { revision: state.project.revision },
            });
            $("#dialog").close();
            render();
            toast("선택한 버전을 복원했습니다");
          })),
    );
}
function renderScript() {
  const p = state.project;
  $("#content").innerHTML =
    page(
      "PRE-PRODUCTION / SCRIPT",
      "시나리오에서 샷으로",
      "장면별 공백 또는 INT. / EXT. 제목을 기준으로 분리합니다.",
    ) +
    `<div class="split"><div class="panel"><label for="script">시나리오</label><textarea id="script" style="min-height:430px" placeholder="EXT. LONDON ALLEY — NIGHT&#10;Fog drifts across the stones.">${esc(p.script)}</textarea><div class="actions" style="margin-top:16px"><button id="save-script">시나리오 저장</button><button id="plan-script" class="primary">샷 분해 미리보기 →</button></div></div><div><div class="panel"><div class="eyebrow">BASELINE PLANNER</div><h2>설계의 출발점</h2><p class="muted small">규칙 기반 분석으로 장면과 샷의 초안을 만듭니다. 문장 분리 결과를 확인하고 추가한 뒤 샷 보드에서 수정하세요.</p><label>기본 샷 길이 (초)</label><input id="shot-seconds" type="number" value="4" min="0.1" max="120" step="0.1"><div class="notice">규칙 기반은 외부 호출 없이 동작합니다. 초안은 새 시퀀스로 추가하며 기존 샷을 보존합니다.</div></div><div class="panel"><h3>장면 목록</h3>${p.scenes.map((s) => `<p class="small">${esc(s.title)}<br><span class="muted">${p.shots.filter((sh) => sh.scene_id === s.scene_id).length} shots</span></p>`).join("")}</div></div></div>`;
  $("#content .page-top .actions").innerHTML =
    '<button id="manage-scenes">장면 / 시퀀스 관리</button>';
  bind("manage-scenes", async () => manageScenes());
  bind("save-script", async () => {
    state.project.script = $("#script").value;
    await saveProject();
  });
  bind("plan-script", async () => {
    const planBase = `/api/projects/${p.project_id}`;
    const body = {
      script: $("#script").value,
      shot_seconds: Number($("#shot-seconds").value),
      revision: p.revision,
      apply: false,
      planner: $("#planner-mode").value,
    };
    if (body.planner === "llm") {
      const config = await api("/api/settings/planner");
      if (!config.base_url || !config.model)
        throw Error("연결 설정에서 LLM 서버 URL과 모델을 먼저 저장하세요");
      if (
        !confirm(
          `시나리오, 프로젝트 제목·세계관·스타일, 캐릭터·공간 자산의 ID·이름·설명·상세 설정을 ${config.base_url} 의 ${config.model} 모델로 전송합니다. 서버의 사용 요금이 발생할 수 있습니다. 계속할까요?`,
        )
      )
        return;
      body.allow_external = true;
      body.planner_config_token = config.config_token;
    }
    const plan = await api(planBase + "/plan", { method: "POST", body });
    if (
      state.project?.project_id !== p.project_id ||
      state.tab !== "Script" ||
      $("#script")?.value !== body.script
    )
      throw Error(
        "분해 중 화면 또는 시나리오가 변경됐습니다. 현재 내용을 보존했습니다. 다시 미리보기 하세요.",
      );
    modal(
      `<h2>샷 분해 확인</h2><p class="muted small">${plan.scenes.length} 장면 · ${plan.shots.length} 샷을 새 시퀀스로 추가합니다. ${esc(plan.model || plan.planner)}</p><p class="field-help">${esc((plan.warnings || []).join(" · "))}${plan.usage?.total_tokens != null ? ` · ${plan.usage.total_tokens} tokens (서버 보고)` : ""}</p><div class="code">${esc(plan.shots.map((s, i) => `${String(i + 1).padStart(2, "0")}  ${s.camera.shot_size}  / ${s.duration}s\n${s.narrative_intent}`).join("\n\n"))}</div><div class="dialog-actions"><button data-close>취소</button><button class="primary" id="apply-plan">확인 후 추가</button></div>`,
    );
    $("#apply-plan").onclick = () =>
      action(async () => {
        const result = await api(
          planBase + `/plan/previews/${plan.preview_id}/apply`,
          {
            method: "POST",
            body: { revision: body.revision },
          },
        );
        state.project = result.project;
        state.dirty = false;
        $("#dialog").close();
        chooseTab("Shot Board");
        toast("장면과 샷을 추가했습니다");
      });
  });
  $("#shot-seconds").insertAdjacentHTML(
    "afterend",
    '<label for="planner-mode">분해 방식</label><select id="planner-mode"><option value="baseline">규칙 기반 · 로컬</option><option value="llm">LLM · 설정한 서버</option></select><p class="field-help">LLM은 연결 설정이 필요합니다. 전송 항목과 서버를 확인한 뒤 호출하며, 결과를 확인할 때 다시 호출하지 않습니다.</p>',
  );
}
function renderAssets() {
  const p = state.project;
  $("#content").innerHTML =
    page(
      "ASSET INTELLIGENCE / LIBRARY",
      "한 번 정의하고, 계속 사용하세요.",
      "캐릭터, 공간, 스타일과 레퍼런스를 작품의 자산으로 관리합니다.",
      '<button id="new-asset" class="primary">＋ 자산 등록</button>',
    ) +
    `<div class="actions" style="margin-bottom:22px">${[
      ["all", "전체"],
      ["character", "캐릭터"],
      ["environment", "공간"],
      ["style", "스타일"],
      ["prop", "소품"],
      ["audio", "오디오"],
      ["workflow", "워크플로"],
      ["3d", "3D"],
    ]
      .map(
        ([k, v]) =>
          `<button class="${state.filter === k ? "gold" : "quiet"}" data-filter="${k}">${v}</button>`,
      )
      .join("")}</div><div class="grid three">${
      p.assets
        .filter((a) => state.filter === "all" || a.kind === state.filter)
        .map(
          (a) =>
            `<article class="asset-card"><div class="asset-top"><span class="asset-symbol">${{ character: "C", environment: "E", style: "S", prop: "P", audio: "A", workflow: "W", "3d": "3D" }[a.kind]}</span><span class="badge">${esc(a.kind)} · v${String(a.version).padStart(3, "0")}</span></div><h3>${esc(a.name)}</h3><div class="muted small">${esc(a.asset_id)}</div><p style="margin-top:14px">${esc(a.description || a.character?.appearance || a.style?.palette || "설명을 입력하세요.")}</p>${
              a.references.length
                ? `<div class="ref-strip">${a.references
                    .slice(0, 4)
                    .map(
                      (id) =>
                        `<a href="${media(id)}" target="_blank" rel="noopener" title="${esc(a.reference_roles?.[id] || a.name)}"><img src="${media(id)}" alt="${esc(a.name)} reference" loading="lazy" onerror="this.hidden=true;this.nextElementSibling.hidden=false"><span hidden class="small">FILE ↗</span></a>`,
                    )
                    .join("")}</div>`
                : ""
            }<div class="row"><span class="muted small grow">${a.references.length} references${a.character?.identity_locked ? " · Identity locked" : ""}</span><button class="quiet" data-asset="${esc(a.asset_id)}">편집 ↗</button></div></article>`,
        )
        .join("") || '<div class="empty">등록된 자산이 없습니다.</div>'
    }</div>`;
  bind("new-asset", async () => editAsset());
  $("#content")
    .querySelectorAll("[data-asset]")
    .forEach((button) => {
      const asset = p.assets.find((a) => a.asset_id === button.dataset.asset);
      if (asset.references.length)
        button.insertAdjacentHTML(
          "beforebegin",
          `<button class="quiet" data-asset-files="${esc(asset.asset_id)}">파일 보기</button>`,
        );
    });
  $("#content")
    .querySelectorAll("[data-asset-files]")
    .forEach(
      (button) =>
        (button.onclick = () =>
          action(() => showAssetFiles(button.dataset.assetFiles))),
    );
  $("#content")
    .querySelectorAll("[data-filter]")
    .forEach(
      (b) =>
        (b.onclick = () => {
          state.filter = b.dataset.filter;
          renderAssets();
        }),
    );
  $("#content")
    .querySelectorAll("[data-asset]")
    .forEach((b) => (b.onclick = () => editAsset(b.dataset.asset)));
}
function editAsset(id) {
  const a = state.project.assets.find((a) => a.asset_id === id) || {
    asset_id: "ASSET_" + crypto.randomUUID().slice(0, 8),
    name: "",
    kind: "character",
    description: "",
    version: 1,
    references: [],
    tags: [],
    character: null,
    environment: null,
    style: null,
  };
  modal(
    `<h2>${id ? "자산 편집" : "자산 등록"}</h2><form><div class="fields"><div><label>이름</label><input name="name" value="${esc(a.name)}" required maxlength="200"></div><div><label>종류</label><select name="kind">${["character", "environment", "style", "prop", "audio", "workflow", "3d"].map((k) => `<option ${a.kind === k ? "selected" : ""}>${k}</option>`).join("")}</select></div><div><label>자산 ID</label><input name="asset_id" value="${esc(a.asset_id)}" pattern="[A-Za-z0-9][A-Za-z0-9_-]{0,79}" ${id ? "readonly" : ""}></div><div><label>버전</label><input name="version" type="number" min="1" value="${a.version}"></div></div><label>설명</label><textarea name="description">${esc(a.description)}</textarea><label>태그 (쉼표로 구분)</label><input name="tags" value="${esc(a.tags.join(", "))}"><label>상세 정보 (JSON)</label><textarea name="details" class="code" rows="7">${esc(JSON.stringify(a.character || a.environment || a.style || {}, null, 2))}</textarea><p class="field-help">캐릭터: appearance, costume, personality, voice, identity_locked / 공간: layout, materials, time_of_day / 스타일: palette, lighting, lens, texture, camera, negative</p><label>레퍼런스 파일 추가</label><input id="asset-files" type="file" multiple accept=".png,.jpg,.jpeg,.webp,.mp4,.wav,.mp3,.glb,.blend,.json"><p class="field-help">기존 레퍼런스 ${a.references.length}개 유지. 파일당 최대 512 MiB.</p><div class="dialog-actions"><button type="button" data-close>취소</button><button class="primary">저장</button></div></form>`,
    async (f) => {
      const next = {
        ...a,
        name: f.get("name"),
        asset_id: f.get("asset_id"),
        kind: f.get("kind"),
        version: Number(f.get("version")),
        description: f.get("description"),
        tags: f
          .get("tags")
          .split(",")
          .map((t) => t.trim())
          .filter(Boolean),
        references: [...a.references],
        character: null,
        environment: null,
        style: null,
      };
      const detail = JSON.parse(f.get("details"));
      if (["character", "environment", "style"].includes(next.kind))
        next[next.kind] = detail;
      for (const file of $("#asset-files").files) {
        const data = new FormData();
        data.append("file", file);
        next.references.push(
          (await api("/api/media", { method: "POST", body: data })).id,
        );
      }
      const draft = structuredClone(state.project);
      const index = draft.assets.findIndex((x) => x.asset_id === id);
      if (index >= 0) draft.assets[index] = next;
      else draft.assets.push(next);
      state.project = await api(purl(), { method: "PUT", body: draft });
      $("#dialog").close();
      render();
      toast("자산을 저장했습니다");
    },
  );
}
function shotMedia(s) {
  const takes = state.project.takes.filter((t) => t.shot_id === s.shot_id);
  return takes.find((t) => t.take_id === s.approved_take_id) || takes.at(-1);
}
function thumb(t, controls = false) {
  if (!t)
    return '<div class="placeholder"><span class="frame-icon"></span><span>AWAITING FIRST FRAME</span></div>';
  const video =
    t.mime_type?.startsWith("video/") || /\.(mp4|mov|webm|mkv)$/i.test(t.label);
  return video
    ? `<video src="${media(t.media_id)}" ${controls ? "controls" : 'muted preload="metadata"'}></video>`
    : `<img src="${media(t.media_id)}" alt="${esc(t.label)}" loading="lazy" onerror="this.hidden=true;this.nextElementSibling.hidden=false"><video src="${media(t.media_id)}" ${controls ? "controls" : ""} hidden></video>`;
}
function renderBoard() {
  const p = state.project,
    s = shot();
  if (s) state.shot = s.shot_id;
  $("#content").innerHTML =
    page(
      "DIRECTION / SHOT BOARD",
      "각 샷에 의도를 담으세요.",
      "샷을 설계하고 레퍼런스를 연결한 뒤 생성 후보를 확인합니다.",
      '<button id="new-shot" class="primary">＋ 샷 추가</button>',
    ) +
    `<div class="split"><div><div class="shot-grid">${p.shots.map((x, i) => `<button class="shot-card ${s?.shot_id === x.shot_id ? "selected" : ""}" data-shot="${esc(x.shot_id)}"><div class="shot-image">${thumb(shotMedia(x))}<span class="shot-num">${String(i + 1).padStart(3, "0")} / ${esc(x.camera.shot_size)}</span></div><div class="shot-meta"><div class="row"><span class="grow">${esc(x.title)}</span>${badge(x.status)}</div><small>${esc(x.shot_id)} · ${x.duration}s</small></div></button>`).join("") || '<div class="empty">첫 번째 샷을 추가하세요.</div>'}</div></div>${s ? `<aside class="detail-sticky"><div class="panel"><div class="eyebrow">SHOT INSPECTOR</div><h2>${esc(s.title)}</h2><p class="muted small">${esc(s.shot_id)}</p><div class="row">${badge(s.status)}<span class="muted small">${s.duration}s · ${s.fps}fps · ${esc(s.aspect_ratio)}</span></div><div class="divider"></div><p class="small">${esc(s.narrative_intent || "연출 의도를 입력하세요.")}</p><p class="muted small">${esc(s.camera.shot_size)} / ${s.camera.focal_length_mm}mm<br>${esc(s.camera.movement)} / ${esc(s.camera.angle)}</p><div class="actions"><button id="edit-shot">샷 편집</button><button id="compile-shot">프롬프트 보기</button></div><div class="divider"></div><label>생성 방식</label><select id="adapter"><option value="mock">Mock · 스토리보드 도형</option><option value="manual">Manual · 외부 결과 등록</option><option value="comfyui">ComfyUI · 워크플로 실행</option></select><p class="field-help">후보 ${s.generation.candidate_count}개 · seed ${s.generation.seed}</p><div class="actions" style="margin-top:13px"><button id="approve-shot" class="gold">샷 승인</button><button id="generate" class="primary">생성 →</button></div><button id="import-take" class="quiet" style="margin-top:12px">외부 결과물 가져오기 ↗</button></div></aside>` : ""}</div>`;
  $("#new-shot").insertAdjacentHTML(
    "beforebegin",
    '<button id="batch-storyboards">누락된 도형 스토리보드 생성</button>',
  );
  bind("batch-storyboards", async () => {
    const result = await api(purl("/storyboards"), {
      method: "POST",
      body: { revision: p.revision },
    });
    state.project = await api(purl());
    if (result.run_ids.length) chooseTab("Generation");
    else toast("테이크가 없는 대기 샷이 없습니다");
  });
  bind("new-shot", async () => editShot());
  if (s) {
    $("#adapter").insertAdjacentHTML(
      "beforeend",
      '<option value="blender">Blender · 3D previs / control pack</option>',
    );
    $("#import-take").insertAdjacentHTML(
      "afterend",
      `<a class="button-link small" style="margin-top:12px" href="${purl(`/shots/${s.shot_id}/blender-bundle`)}">Blender 작업 ZIP ↓</a>`,
    );
    bind("edit-shot", async () => editShot(s.shot_id));
    bind("compile-shot", showPrompt);
    bind("approve-shot", async () => {
      state.project = await api(purl(`/shots/${s.shot_id}/approve`), {
        method: "POST",
        body: { revision: p.revision },
      });
      render();
      toast("샷을 승인했습니다");
    });
    bind("generate", async () => {
      await api(purl(`/shots/${s.shot_id}/generate`), {
        method: "POST",
        body: { adapter: $("#adapter").value, revision: p.revision },
      });
      state.project = await api(purl());
      chooseTab("Generation");
    });
    bind("import-take", async () => importTake(s.shot_id));
  }
  $("#content")
    .querySelectorAll("[data-shot]")
    .forEach(
      (b) =>
        (b.onclick = () => {
          state.shot = b.dataset.shot;
          renderBoard();
        }),
    );
}
function editShot(id) {
  const p = state.project;
  const s = p.shots.find((s) => s.shot_id === id) || {
    shot_id: "SH_" + crypto.randomUUID().slice(0, 8),
    scene_id: p.scenes[0]?.scene_id,
    title: "New shot",
    duration: 4,
    fps: 24,
    aspect_ratio: "16:9",
    narrative_intent: "",
    characters: [],
    environment: null,
    style: null,
    style_override: {},
    action: { subject: "", description: "", emotion: "" },
    camera: {
      shot_size: "medium",
      focal_length_mm: 50,
      movement: "static",
      angle: "eye_level",
    },
    lighting: { key: "", fill: "" },
    references: {},
    generation: {
      workflow: "text_to_video",
      quality_profile: "draft",
      candidate_count: 1,
      seed: 201,
    },
    status: "planned",
    approved_take_id: null,
  };
  const assetOptions = (kind, current) =>
    '<option value="">미지정</option>' +
    p.assets
      .filter((a) => a.kind === kind)
      .map(
        (a) =>
          `<option value="${esc(a.asset_id)}" ${a.asset_id === current ? "selected" : ""}>${esc(a.name)}</option>`,
      )
      .join("");
  modal(
    `<h2>${id ? "샷 편집" : "샷 추가"}</h2><form><label>제목</label><input name="title" value="${esc(s.title)}" required maxlength="200"><div class="fields"><div><label>장면</label><select name="scene_id">${p.scenes.map((sc) => `<option value="${esc(sc.scene_id)}" ${s.scene_id === sc.scene_id ? "selected" : ""}>${esc(sc.title)}</option>`).join("")}</select></div><div><label>길이 (초)</label><input name="duration" type="number" min="0.1" max="120" step="0.1" value="${s.duration}"></div><div><label>FPS</label><input name="fps" type="number" min="1" max="120" value="${s.fps}"></div><div><label>화면비</label><select name="aspect_ratio">${["16:9", "9:16", "1:1", "2.39:1", "4:3"].map((r) => `<option ${r === s.aspect_ratio ? "selected" : ""}>${r}</option>`).join("")}</select></div></div><label>연출 의도</label><textarea name="narrative_intent">${esc(s.narrative_intent)}</textarea><label>액션</label><textarea name="action">${esc(s.action.description)}</textarea><div class="fields"><div><label>감정</label><input name="emotion" value="${esc(s.action.emotion)}"></div><div><label>캐릭터 (복수 선택 가능)</label><select name="characters" multiple size="3">${p.assets
      .filter((a) => a.kind === "character")
      .map(
        (a) =>
          `<option value="${esc(a.asset_id)}" ${s.characters.includes(a.asset_id) ? "selected" : ""}>${esc(a.name)}</option>`,
      )
      .join(
        "",
      )}</select></div><div><label>공간</label><select name="environment">${assetOptions("environment", s.environment)}</select></div><div><label>스타일 자산</label><select name="style">${assetOptions("style", s.style)}</select></div><div><label>샷 크기</label><input name="shot_size" value="${esc(s.camera.shot_size)}"></div><div><label>초점거리 (mm)</label><input name="focal_length_mm" type="number" min="1" max="2000" value="${s.camera.focal_length_mm}"></div><div><label>카메라 이동</label><input name="movement" value="${esc(s.camera.movement)}"></div><div><label>앵글</label><input name="angle" value="${esc(s.camera.angle)}"></div><div><label>주광</label><input name="key" value="${esc(s.lighting.key)}"></div><div><label>보조광</label><input name="fill" value="${esc(s.lighting.fill)}"></div><div><label>후보 수</label><input name="candidate_count" type="number" min="1" max="8" value="${s.generation.candidate_count}"></div><div><label>시드</label><input name="seed" type="number" min="0" max="9007199254740991" value="${s.generation.seed}"></div></div><label>워크플로</label><select name="workflow">${["text_to_video", "image_to_video", "3d_guided", "video_to_video", "conventional_cg"].map((w) => `<option ${w === s.generation.workflow ? "selected" : ""}>${w}</option>`).join("")}</select><label>레퍼런스 (media ID / JSON)</label><textarea name="references" class="code">${esc(JSON.stringify(s.references, null, 2))}</textarea><label>샷 스타일 override (JSON)</label><textarea name="style_override" class="code">${esc(JSON.stringify(s.style_override, null, 2))}</textarea><p class="field-help">내용을 편집하면 샷 승인 상태가 계획으로 돌아갑니다. 기존 테이크와 리뷰 이력은 보존됩니다.</p><div class="dialog-actions"><button type="button" data-close>취소</button><button class="primary">저장</button></div></form>`,
    async (f) => {
      const next = structuredClone(s);
      for (const key of [
        "title",
        "scene_id",
        "narrative_intent",
        "aspect_ratio",
      ])
        next[key] = f.get(key);
      next.duration = Number(f.get("duration"));
      next.fps = Number(f.get("fps"));
      next.characters = f.getAll("characters");
      next.environment = f.get("environment") || null;
      next.style = f.get("style") || null;
      next.action = {
        ...s.action,
        description: f.get("action"),
        emotion: f.get("emotion"),
      };
      next.camera = {
        shot_size: f.get("shot_size"),
        focal_length_mm: Number(f.get("focal_length_mm")),
        movement: f.get("movement"),
        angle: f.get("angle"),
      };
      next.lighting = { key: f.get("key"), fill: f.get("fill") };
      next.generation = {
        ...s.generation,
        candidate_count: Number(f.get("candidate_count")),
        seed: Number(f.get("seed")),
        workflow: f.get("workflow"),
      };
      next.references = await readReferenceFields(f);
      next.style_override = JSON.parse(f.get("style_override"));
      next.status = "planned";
      next.approved_take_id = null;
      const draft = structuredClone(p);
      const index = draft.shots.findIndex((x) => x.shot_id === id);
      if (index >= 0) draft.shots[index] = next;
      else draft.shots.push(next);
      state.project = await api(purl(), { method: "PUT", body: draft });
      state.shot = next.shot_id;
      $("#dialog").close();
      render();
      toast("샷을 저장했습니다");
    },
  );
}
async function showPrompt() {
  const s = shot();
  const compiled = await api(purl(`/shots/${s.shot_id}/compile`));
  modal(
    `<h2>Compiled prompt</h2><p class="muted small">${esc(s.shot_id)} · ${esc(compiled.routing.workflow)}</p><div class="code" id="compiled-text">${esc(compiled.prompt)}</div><label>Negative prompt</label><div class="code">${esc(compiled.negative_prompt || "(none)")}</div><label>연결된 레퍼런스</label><div class="code">${esc(JSON.stringify(compiled.references, null, 2))}</div><div class="notice">카메라·길이 값은 연출 의도입니다. 모델이 정확히 따르는 것은 보장되지 않습니다.</div><div class="dialog-actions"><button id="copy-prompt">복사</button><button data-close>닫기</button></div>`,
  );
  $("#copy-prompt").onclick = () =>
    action(async () => {
      await navigator.clipboard.writeText(compiled.prompt);
      toast("프롬프트를 복사했습니다");
    });
}
function importTake(shotId, runId = null) {
  modal(
    `<h2>외부 결과물 가져오기</h2><p class="muted small">${esc(shotId)} · 이미지 또는 영상</p><form><label>결과물 파일</label><input name="file" type="file" required accept=".png,.jpg,.jpeg,.webp,.gif,.mp4,.mov,.webm,.mkv"><label>테이크 이름 (비우면 파일명)</label><input name="label"><div class="dialog-actions"><button type="button" data-close>취소</button><button class="primary">등록</button></div></form>`,
    async (f) => {
      const file = f.get("file");
      const data = new FormData();
      data.append("file", file);
      const m = await api("/api/media", { method: "POST", body: data });
      state.project = await api(purl(`/shots/${shotId}/takes`), {
        method: "POST",
        body: {
          media_id: m.id,
          label: f.get("label") || file.name,
          run_id: runId,
          revision: state.project.revision,
        },
      });
      state.shot = shotId;
      $("#dialog").close();
      chooseTab("Review");
      toast("테이크를 등록했습니다");
    },
  );
}
function renderGeneration() {
  const p = state.project;
  $("#content").innerHTML =
    page(
      "PRODUCTION / GENERATION",
      "생성 작업",
      "실제 작업 상태와 오류를 기록합니다. 진행률을 추정해서 표시하지 않습니다.",
      '<button id="refresh-runs">↻ 상태 확인</button>',
    ) +
    `<div class="panel flush"><div class="table-wrap"><table class="table"><thead><tr><th>SHOT / RUN</th><th>ADAPTER</th><th>STATUS</th><th>SEED / COST</th><th>ACTIONS</th></tr></thead><tbody>${
      p.runs
        .slice()
        .reverse()
        .map(
          (r) =>
            `<tr><td class="title-cell">${esc(p.shots.find((s) => s.shot_id === r.shot_id)?.title)}<div class="muted small">${esc(r.run_id)}</div>${r.error ? `<div class="notice">${esc(r.error)}</div>` : ""}</td><td>${esc(r.adapter)}</td><td>${badge(r.status)}${r.status === "running" ? '<span class="spinner" style="margin-left:8px"></span>' : ""}</td><td>${r.seed}<div class="muted small">${r.cost === null ? "비용 미집계" : r.cost + " " + esc(r.currency)}</div></td><td><div class="actions">${r.status === "awaiting_import" ? `<button data-import-run="${esc(r.run_id)}">가져오기</button>` : ""}${["queued", "running", "awaiting_import"].includes(r.status) ? `<button class="quiet" data-cancel="${esc(r.run_id)}">취소</button>` : ""}<button class="quiet" data-run="${esc(r.run_id)}">상세</button></div></td></tr>`,
        )
        .join("") ||
      '<tr><td colspan="5"><div class="empty">샷 보드에서 첫 생성 작업을 시작하세요.</div></td></tr>'
    }</tbody></table></div></div><div class="notice">ComfyUI의 실행 중 작업은 ComfyUI 화면에서 중단하세요. 다른 작업에 영향을 주는 서버 전체 interrupt는 보내지 않습니다.</div>`;
  $("#content")
    .querySelectorAll("[data-run]")
    .forEach((button) => {
      const run = p.runs.find((run) => run.run_id === button.dataset.run);
      if (["failed", "cancelled"].includes(run.status)) {
        button.insertAdjacentHTML(
          "beforebegin",
          `<button data-retry="${esc(run.run_id)}">동일 설정 재시도</button>`,
        );
      }
    });
  $("#content")
    .querySelectorAll("[data-retry]")
    .forEach(
      (button) =>
        (button.onclick = () =>
          action(async () => {
            await api(purl(`/runs/${button.dataset.retry}/retry`), {
              method: "POST",
              body: { revision: state.project.revision },
            });
            state.project = await api(purl());
            render();
          })),
    );
  bind("refresh-runs", refreshRuns);
  $("#content")
    .querySelectorAll("[data-cancel]")
    .forEach(
      (b) =>
        (b.onclick = () =>
          action(async () => {
            state.project = await api(
              purl(`/runs/${b.dataset.cancel}/cancel`),
              { method: "POST" },
            );
            render();
          })),
    );
  $("#content")
    .querySelectorAll("[data-import-run]")
    .forEach(
      (b) =>
        (b.onclick = () => {
          const r = p.runs.find((r) => r.run_id === b.dataset.importRun);
          importTake(r.shot_id, r.run_id);
        }),
    );
  $("#content")
    .querySelectorAll("[data-run]")
    .forEach(
      (b) =>
        (b.onclick = () => {
          const r = p.runs.find((r) => r.run_id === b.dataset.run);
          modal(
            `<h2>생성 이력</h2><div class="code">${esc(JSON.stringify(r, null, 2))}</div>`,
          );
        }),
    );
}
async function refreshRuns() {
  for (const r of state.project.runs.filter(
    (r) =>
      r.adapter === "comfyui" &&
      r.provider_job_id &&
      ["running", "queued"].includes(r.status),
  )) {
    await api(purl(`/runs/${r.run_id}/refresh`), { method: "POST" });
  }
  state.project = await api(purl());
  render();
}
function renderReview() {
  const p = state.project,
    s = shot();
  if (s) state.shot = s.shot_id;
  const takes = p.takes.filter((t) => t.shot_id === s?.shot_id);
  $("#content").innerHTML =
    page(
      "DIRECTING / TAKE REVIEW",
      "최종 선택은 감독의 몫입니다.",
      "후보를 비교하고, 유지할 부분과 수정할 부분을 기록합니다.",
    ) +
    `<div class="row" style="margin-bottom:24px"><label for="review-shot" style="margin:0">샷 선택</label><select id="review-shot" style="max-width:430px">${p.shots.map((x) => `<option value="${esc(x.shot_id)}" ${x.shot_id === s?.shot_id ? "selected" : ""}>${esc(x.shot_id)} — ${esc(x.title)}</option>`).join("")}</select><button id="review-import">테이크 가져오기</button></div><div class="grid">${takes.map((t) => `<article class="take-card ${s.approved_take_id === t.take_id ? "approved" : ""}"><div class="shot-image">${thumb(t, true)}</div><div class="take-body"><div class="row"><h3 class="grow" style="margin:0">${esc(t.label)}</h3>${s.approved_take_id === t.take_id ? badge("final") : badge(t.provider)}</div><p class="muted small" style="margin-top:6px">${esc(t.take_id)} · ${t.seed === null ? "manual" : `seed ${t.seed}`}</p><div class="actions"><button class="gold" data-review="${esc(t.take_id)}" data-decision="approve">최종 승인</button><button data-review="${esc(t.take_id)}" data-decision="revise">수정 요청</button><button class="quiet" data-review="${esc(t.take_id)}" data-decision="reject">제외</button><a class="quiet small" href="${media(t.media_id)}" target="_blank" rel="noopener">원본 ↗</a></div></div></article>`).join("") || '<div class="empty">이 샷의 테이크가 없습니다. 샷 보드에서 생성하거나 외부 결과물을 등록하세요.</div>'}</div><div class="section-label">REVIEW HISTORY</div><div class="panel">${
      p.reviews
        .filter((r) => r.shot_id === s?.shot_id)
        .slice()
        .reverse()
        .map(
          (r) =>
            `<p class="small"><span class="badge">${esc(r.decision)}</span> ${esc(r.notes || "(메모 없음)")}<br><span class="muted">${esc(r.take_id)} · ${esc(new Date(r.created_at).toLocaleString())}${r.preserve.length ? "<br>유지: " + esc(r.preserve.join(", ")) : ""}${r.change.length ? "<br>수정: " + esc(r.change.join(", ")) : ""}</span></p>`,
        )
        .join("") || '<span class="muted small">리뷰 기록이 없습니다.</span>'
    }</div>`;
  $("#content")
    .querySelectorAll(".take-card")
    .forEach((card) => {
      const id = card.querySelector("[data-review]")?.dataset.review;
      const take = takes.find((t) => t.take_id === id);
      if (take)
        card
          .querySelector(".take-body")
          .insertAdjacentHTML("beforeend", qcMarkup(take));
    });
  $("#content")
    .querySelectorAll("[data-qc]")
    .forEach(
      (button) =>
        (button.onclick = () =>
          action(async () => {
            state.project = await api(purl(`/takes/${button.dataset.qc}/qc`), {
              method: "POST",
            });
            render();
            toast("미디어 기술 검사를 저장했습니다");
          })),
    );
  $("#review-shot").onchange = (e) => {
    state.shot = e.target.value;
    renderReview();
  };
  bind("review-import", async () => {
    if (s) importTake(s.shot_id);
  });
  if (takes.length >= 2) {
    $("#review-import").insertAdjacentHTML(
      "afterend",
      '<button id="compare-takes" class="primary">A/B 비교</button>',
    );
    bind("compare-takes", async () =>
      window.P201Compare.open({
        takes,
        shot: s,
        mediaUrl: media,
        modal,
        onReview: reviewTake,
        setCleanup: (cleanup) => {
          modalCleanup = cleanup;
        },
      }),
    );
  }
  $("#content")
    .querySelectorAll("[data-review]")
    .forEach(
      (b) =>
        (b.onclick = () => reviewTake(b.dataset.review, b.dataset.decision)),
    );
}
function reviewTake(takeId, decision) {
  const s = shot();
  modal(
    `<h2>${{ approve: "최종 테이크 승인", revise: "수정 요청", reject: "테이크 제외" }[decision]}</h2><form><label>감독 메모</label><textarea name="notes"></textarea><label>유지할 요소 (한 줄에 하나)</label><textarea name="preserve" placeholder="캐릭터 외형&#10;조명"></textarea><label>수정할 내용 (한 줄에 하나)</label><textarea name="change" placeholder="카메라 이동 속도를 줄이기"></textarea><div class="dialog-actions"><button type="button" data-close>취소</button><button class="primary">기록</button></div></form>`,
    async (f) => {
      state.project = await api(purl(`/shots/${s.shot_id}/review`), {
        method: "POST",
        body: {
          take_id: takeId,
          decision,
          notes: f.get("notes"),
          preserve: f.get("preserve").split("\n").filter(Boolean),
          change: f.get("change").split("\n").filter(Boolean),
          revision: state.project.revision,
        },
      });
      $("#dialog").close();
      render();
      toast("리뷰를 기록했습니다");
    },
  );
}
function renderTimeline() {
  const p = state.project,
    clips = p.timeline.clips;
  const duration = clips.reduce((a, c) => a + c.duration, 0);
  $("#content").innerHTML =
    page(
      "POST-PRODUCTION / TIMELINE",
      "이야기의 호흡을 연결하세요.",
      `${clips.length} clips · ${duration.toFixed(1)} seconds · ${p.timeline.fps} fps`,
      '<button id="timeline-all">전체 샷으로 구성</button><button class="primary" id="save-timeline">타임라인 저장</button>',
    ) +
    `<div class="timeline-ribbon">${clips.map((c, i) => `<div class="timeline-clip" style="flex-grow:${c.duration}">${String(i + 1).padStart(2, "0")} / ${esc(p.shots.find((s) => s.shot_id === c.shot_id)?.title)}<span>${c.duration}s</span></div>`).join("") || '<span class="muted small">타임라인이 비어 있습니다.</span>'}</div><div class="panel flush"><div class="table-wrap"><table class="table"><thead><tr><th>SHOT</th><th>TAKE</th><th>IN (s)</th><th>DURATION (s)</th><th>ORDER</th></tr></thead><tbody>${clips
      .map(
        (c, i) =>
          `<tr data-clip="${i}"><td class="title-cell">${esc(p.shots.find((s) => s.shot_id === c.shot_id)?.title)}</td><td><select data-field="take_id"><option value="">승인된 테이크 / 없으면 도형</option>${p.takes
            .filter((t) => t.shot_id === c.shot_id)
            .map(
              (t) =>
                `<option value="${esc(t.take_id)}" ${c.take_id === t.take_id ? "selected" : ""}>${esc(t.label)}</option>`,
            )
            .join(
              "",
            )}</select></td><td><input data-field="trim_in" type="number" min="0" step="0.1" value="${c.trim_in}"></td><td><input data-field="duration" type="number" min="0.1" max="120" step="0.1" value="${c.duration}"></td><td><div class="actions"><button class="quiet" data-move="${i}" data-delta="-1" aria-label="위로">↑</button><button class="quiet" data-move="${i}" data-delta="1" aria-label="아래로">↓</button><button class="quiet" data-remove="${i}" aria-label="삭제">×</button></div></td></tr>`,
      )
      .join(
        "",
      )}</tbody></table></div></div><div class="row"><label for="timeline-fps">출력 FPS</label><input id="timeline-fps" style="width:90px" type="number" min="1" max="120" value="${p.timeline.fps}"><button id="add-clip">＋ 클립 추가</button></div><div class="notice">MP4는 1280×720 편집 확인용입니다. 등록한 오디오의 배치와 게인을 반영하며, 오디오가 없으면 무음입니다.</div>`;
  function collect() {
    document.querySelectorAll("[data-clip]").forEach((row) => {
      const c = clips[Number(row.dataset.clip)];
      row
        .querySelectorAll("[data-field]")
        .forEach(
          (el) =>
            (c[el.dataset.field] =
              el.dataset.field === "take_id"
                ? el.value || null
                : Number(el.value)),
        );
    });
    p.timeline.fps = Number($("#timeline-fps").value);
    collectAudioEdits();
  }
  bind("save-timeline", async () => {
    collect();
    await saveProject();
  });
  bind("timeline-all", async () => {
    p.timeline.clips = p.shots.map((s) => ({
      shot_id: s.shot_id,
      take_id: null,
      trim_in: 0,
      duration: s.duration,
    }));
    await saveProject();
  });
  $("#content")
    .querySelectorAll("[data-move]")
    .forEach(
      (b) =>
        (b.onclick = () => {
          collect();
          const i = Number(b.dataset.move),
            j = i + Number(b.dataset.delta);
          if (j >= 0 && j < clips.length) {
            [clips[i], clips[j]] = [clips[j], clips[i]];
            markDirty();
            renderTimeline();
          }
        }),
    );
  $("#content")
    .querySelectorAll("[data-remove]")
    .forEach(
      (b) =>
        (b.onclick = () => {
          collect();
          clips.splice(Number(b.dataset.remove), 1);
          markDirty();
          renderTimeline();
        }),
    );
  bind("add-clip", async () => {
    collect();
    modal(
      `<h2>클립 추가</h2><form><label>샷</label><select name="shot_id">${p.shots.map((s) => `<option value="${esc(s.shot_id)}">${esc(s.title)}</option>`).join("")}</select><div class="dialog-actions"><button type="button" data-close>취소</button><button class="primary">추가</button></div></form>`,
      async (f) => {
        const s = p.shots.find((s) => s.shot_id === f.get("shot_id"));
        if (!s) throw Error("추가할 샷이 없습니다");
        p.timeline.clips.push({
          shot_id: s.shot_id,
          take_id: null,
          trim_in: 0,
          duration: s.duration,
        });
        markDirty();
        $("#dialog").close();
        renderTimeline();
      },
    );
  });
  renderAudioPanel(collect);
}
function renderExport() {
  $("#content").innerHTML =
    page(
      "DELIVERY / EXPORT",
      "작품의 다음 단계로.",
      "제작 데이터와 미디어를 옮기거나 편집 프로그램으로 인계하세요.",
    ) +
    `<div class="grid"><div class="panel"><div class="eyebrow">01 / PORTABLE BACKUP</div><h2>프로젝트 ZIP</h2><p class="muted small">프로젝트 JSON, 미디어, 자산 레퍼런스와 manifest를 함께 저장합니다. 다른 컴퓨터에서 가져오기로 복원할 수 있습니다.</p><a class="button-link" href="${purl("/export/zip")}">ZIP 다운로드 ↓</a></div><div class="panel"><div class="eyebrow">02 / EDITORIAL HANDOFF</div><h2>OpenTimelineIO</h2><p class="muted small">클립 순서, 인점, 길이와 상대 미디어 경로를 담습니다. ZIP의 project.json과 같은 폴더에 저장하고 편집기 호환성을 확인하세요.</p><a class="button-link" href="${purl("/export/otio")}">OTIO 다운로드 ↓</a></div><div class="panel"><div class="eyebrow">03 / STRUCTURED DATA</div><h2>프로젝트 JSON / Schema</h2><p class="muted small">제작 프로토콜과 이력을 기계가 읽을 수 있는 형식으로 내보냅니다. 미디어를 포함한 이동은 ZIP을 사용하세요.</p><div class="actions"><a class="button-link" href="${purl("/export/json")}">JSON ↓</a><a class="small muted" href="/api/schemas" target="_blank" rel="noopener">JSON Schema ↗</a></div></div><div class="panel"><div class="eyebrow">04 / EDITORIAL PREVIEW</div><h2>편집 프리뷰 MP4</h2><p class="muted small">저장된 타임라인을 FFmpeg로 렌더합니다. 1280×720, 최대 10분. 생성된 스토리보드와 가져온 영상·이미지를 연결합니다.</p><button class="primary" id="render-preview">프리뷰 렌더 →</button><div id="export-jobs" style="margin-top:16px"></div></div></div>`;
  bind("render-preview", async () => {
    const job = await api(purl("/preview"), { method: "POST" });
    state.exports.push(job.export_id);
    renderExportJobs();
    toast("프리뷰 렌더를 시작했습니다");
  });
  renderExportJobs();
}
async function renderExportJobs() {
  const el = $("#export-jobs");
  if (!el) return;
  const projectId = state.project.project_id;
  const results = (await api(purl("/exports"))).map((job) => ({
    id: job.export_id,
    ...job,
  }));
  if (!$("#export-jobs") || projectId !== state.project?.project_id) return;
  $("#export-jobs").innerHTML = results
    .map(
      (j) =>
        `<p class="small">${badge(j.status)} ${j.status === "succeeded" ? `<a href="/api/exports/${j.id}/file">MP4 다운로드 ↓</a>` : j.status === "failed" ? esc(j.error) : '<span class="muted">렌더 중…</span>'}</p>`,
    )
    .join("");
}
async function renderSettings() {
  const config = await api("/api/settings/comfyui");
  if (state.tab !== "Settings") return;
  state.settingsDirty.clear();
  $("#content").innerHTML =
    page(
      "WORKSPACE / INTEGRATIONS",
      "모델이 바뀌어도, 제작은 이어집니다.",
      "LLM 플래너, ComfyUI 워크플로와 선택형 Blender 렌더를 연결합니다.",
    ) +
    `<div class="panel"><div class="eyebrow">COMFYUI ADAPTER</div><label for="comfy-url">서버 URL</label><input id="comfy-url" value="${esc(config.base_url)}"><label for="comfy-workflow">API 형식 workflow JSON</label><textarea id="comfy-workflow" class="code" rows="12">${esc(JSON.stringify(config.workflow, null, 2))}</textarea><p class="field-help">ComfyUI에서 API 형식으로 내보낸 노드 그래프를 사용하세요. 모델 파일과 custom node는 ComfyUI에서 직접 설치합니다.</p><label for="comfy-bindings">입력 bindings JSON</label><textarea id="comfy-bindings" class="code" rows="8">${esc(
      JSON.stringify(
        config.bindings.length
          ? config.bindings
          : [
              { node_id: "6", input: "text", source: "prompt" },
              { node_id: "3", input: "seed", source: "seed" },
            ],
        null,
        2,
      ),
    )}</textarea><p class="field-help">source: prompt, negative_prompt, seed, duration, fps, start_frame, end_frame, depth, pose, source_video. 이미지 조건은 media ID를 ComfyUI로 업로드합니다. 영상 입력은 해당 워크플로에서 수동으로 연결하세요.</p><div class="actions" style="margin-top:20px"><button class="primary" id="save-comfy">설정 저장</button><button id="test-comfy">연결 확인</button></div><div id="comfy-result"></div></div><div class="grid"><div class="panel"><h3>Mock adapter</h3><p class="muted small">GPU와 API 없이 제작 흐름을 검증합니다. 시드별 도형 스토리보드를 생성하며 AI 영상으로 표시하지 않습니다.</p></div><div class="panel"><h3>Manual adapter</h3><p class="muted small">API가 없는 서비스, Blender 렌더 또는 외부 제작 결과를 등록합니다. 실사용 모델 호출은 별도 서비스의 설치와 권한이 필요합니다.</p></div></div><div class="notice">이 앱은 개인용 로컬 워크스페이스입니다. 로그인이나 팀 권한 관리가 없으므로 인터넷에 직접 공개하지 마세요. LLM 텍스트 플래너 외의 클라우드 영상·음성 생성 연결은 아직 제공하지 않습니다.</div>`;
  bind("save-comfy", async () => {
    const workflow = JSON.parse($("#comfy-workflow").value),
      bindings = JSON.parse($("#comfy-bindings").value);
    await api("/api/settings/comfyui", {
      method: "PUT",
      body: { base_url: $("#comfy-url").value, workflow, bindings },
    });
    state.settingsDirty.delete("comfyui");
    state.dirty = state.settingsDirty.size > 0;
    toast("ComfyUI 설정을 저장했습니다");
  });
  bind("test-comfy", async () => {
    const r = await api("/api/settings/comfyui/test", {
      method: "POST",
      body: { base_url: $("#comfy-url").value },
    });
    $("#comfy-result").textContent = r.connected ? "연결되었습니다." : "";
    toast("ComfyUI 서버에 연결되었습니다");
  });
  associateLabels($("#content"));
  renderBlenderSettings().catch((error) => toast(error.message, true));
  renderPlannerSettings().catch((error) => toast(error.message, true));
}

async function renderPlannerSettings() {
  const config = await api("/api/settings/planner");
  if (state.tab !== "Settings" || $("#planner-settings")) return;
  $("#content .page-top").insertAdjacentHTML(
    "afterend",
    `<section class="panel" id="planner-settings" data-settings-group="planner"><div class="eyebrow">OPTIONAL / LLM PLANNER</div><h2>시나리오에서 샷 초안으로</h2><p class="muted small">Chat Completions 호환 서버를 직접 지정합니다. 저장이나 모델 목록 확인으로 시나리오를 전송하지 않습니다.</p><label>API base URL (보통 /v1까지)</label><input id="planner-url" value="${esc(config.base_url)}" placeholder="http://127.0.0.1:1234/v1"><label>모델 ID</label><input id="planner-model" value="${esc(config.model)}"><label>API 키 환경변수 이름 (키 자체를 입력하지 마세요)</label><input id="planner-key-env" value="${esc(config.api_key_env)}"><p class="field-help">현재 설정된 환경변수: ${config.key_ready ? "존재함" : "없음 · 인증 없는 로컬 서버 가능"}. P201_로 시작하는 환경변수를 앱 실행 전에 설정합니다. 키는 브라우저·프로젝트·ZIP에 저장하지 않습니다.</p><div class="fields"><div><label>시간 제한 (초)</label><input id="planner-timeout" type="number" min="10" max="300" value="${config.timeout}"></div><div><label>출력 토큰 상한</label><input id="planner-tokens" type="number" min="256" max="16384" value="${config.max_tokens}"></div><div><label>토큰 필드</label><select id="planner-token-parameter">${["max_tokens", "max_completion_tokens"].map((key) => `<option ${config.token_parameter === key ? "selected" : ""}>${key}</option>`).join("")}</select></div><div><label>JSON mode</label><select id="planner-json"><option value="true" ${config.json_mode ? "selected" : ""}>json_object 전송</option><option value="false" ${!config.json_mode ? "selected" : ""}>프롬프트로만 요청</option></select></div></div><div class="actions" style="margin-top:18px"><button class="primary" id="save-planner">플래너 설정 저장</button><button id="test-planner">모델 목록 확인</button></div><p id="planner-result" class="field-help">실제 모델 서버는 별도 설치가 필요합니다. 서버별 JSON mode·토큰 필드 지원을 확인하세요.</p></section>`,
  );
  const values = () => ({
    base_url: $("#planner-url").value.trim(),
    model: $("#planner-model").value.trim(),
    api_key_env: $("#planner-key-env").value.trim(),
    timeout: Number($("#planner-timeout").value),
    max_tokens: Number($("#planner-tokens").value),
    token_parameter: $("#planner-token-parameter").value,
    json_mode: $("#planner-json").value === "true",
  });
  bind("save-planner", async () => {
    await api("/api/settings/planner", { method: "PUT", body: values() });
    state.settingsDirty.delete("planner");
    state.dirty = state.settingsDirty.size > 0;
    toast("플래너 설정을 저장했습니다");
  });
  bind("test-planner", async () => {
    const result = await api("/api/settings/planner/test", {
      method: "POST",
      body: values(),
    });
    $("#planner-result").textContent = result.models.length
      ? `모델: ${result.models.join(", ")}`
      : "연결됨 · 모델 목록이 비어 있습니다";
  });
  associateLabels($("#planner-settings"));
}
$("#new-project").onclick = () => leaveDraft(newProject);
$("#import-project").onclick = () =>
  leaveDraft(() => $("#project-file").click());
$("#project-select").onchange = (e) => {
  const id = e.target.value;
  $("#project-select").value = state.project?.project_id || "";
  if (id) leaveDraft(() => action(() => loadProject(id)));
};
$("#reload").onclick = () =>
  leaveDraft(() =>
    action(async () => {
      if (state.project) await loadProject(state.project.project_id);
      else render();
    }),
  );
$("#project-file").onchange = (e) =>
  action(async () => {
    const file = e.target.files[0];
    if (!file) return;
    const data = new FormData();
    data.append("file", file);
    state.project = await api("/api/import", { method: "POST", body: data });
    state.dirty = false;
    await listProjects();
    render();
    toast("프로젝트를 가져왔습니다");
    e.target.value = "";
  });
setInterval(() => {
  if (state.busy || $("#dialog").open) return;
  if (state.project && state.tab === "Generation") action(refreshRuns);
  if (state.tab === "Export")
    renderExportJobs().catch((e) => toast(e.message, true));
}, 3500);

$("#content").addEventListener("input", (event) => {
  if (
    event.target.matches("input,textarea,select") &&
    ["Script", "Timeline", "Settings"].includes(state.tab)
  ) {
    if (state.tab === "Settings")
      state.settingsDirty.add(
        event.target.closest("[data-settings-group]")?.dataset.settingsGroup ||
          "comfyui",
      );
    markDirty();
  }
});
window.addEventListener("beforeunload", (event) => {
  if (state.dirty) {
    event.preventDefault();
    event.returnValue = "";
  }
});
action(async () => {
  await listProjects();
  const previous = localStorage.getItem("p201-project");
  if (state.projects.some((p) => p.project_id === previous))
    await loadProject(previous);
  else if (state.projects.length)
    await loadProject(state.projects[0].project_id);
  else render();
});

function qcMarkup(take) {
  const qc = take.technical_qc;
  const shot = state.project.shots.find(
    (shot) => shot.shot_id === take.shot_id,
  );
  const stale =
    qc &&
    (qc.expected.duration !== shot.duration ||
      qc.expected.fps !== shot.fps ||
      qc.expected.aspect_ratio !== shot.aspect_ratio);
  return `<div class="divider"></div><div class="row"><span class="small grow">기술 검사 ${qc ? badge(stale ? "warning" : qc.verdict) : '<span class="muted">미검사</span>'}</span><button class="quiet" data-qc="${esc(take.take_id)}">${qc ? "다시 검사" : "파일 검사"}</button></div>${stale ? '<p class="field-help">검사 이후 샷 규격이 변경됐습니다. 현재 규격으로 다시 검사하세요.</p>' : ""}${
    qc
      ? `<p class="muted small">${esc(qc.measurements.width || "?")} × ${esc(qc.measurements.height || "?")}${qc.measurements.fps ? " · " + esc(qc.measurements.fps) + "fps" : ""}${qc.measurements.duration ? " · " + esc(qc.measurements.duration) + "s" : ""}</p>${qc.checks
          .filter((c) => c.status !== "pass")
          .map(
            (c) => `<p class="small">${badge(c.status)} ${esc(c.detail)}</p>`,
          )
          .join(
            "",
          )}<p class="field-help">파일 규격과 첫 프레임 검사입니다. 인물·스타일·시간 일관성 AI 평가는 수행하지 않습니다.</p>`
      : ""
  }`;
}

function referenceFields(refs) {
  const p = state.project;
  const candidates = new Map();
  p.assets
    .filter((a) => !["audio", "workflow"].includes(a.kind))
    .forEach((a) =>
      a.references.forEach((id, i) => {
        const role = a.reference_roles?.[id];
        if (
          a.kind === "3d" &&
          role &&
          !/^(rgb|multilayer_conditions)/.test(role)
        )
          return;
        candidates.set(id, `${a.name} / ${role || "reference " + (i + 1)}`);
      }),
    );
  p.takes.forEach((t) =>
    candidates.set(
      t.media_id,
      `${p.shots.find((s) => s.shot_id === t.shot_id)?.title || t.shot_id} / ${t.label} / ${t.take_id.slice(-6)}`,
    ),
  );
  Object.values(refs)
    .filter((id) => id?.startsWith("MEDIA_"))
    .forEach((id) => {
      if (!candidates.has(id)) candidates.set(id, id);
    });
  return `<div class="panel" style="margin-top:18px"><h3>샷 레퍼런스 연결</h3><p class="field-help">등록된 파일을 선택하거나 새 파일을 업로드합니다. 이 선택은 아래 고급 JSON보다 우선합니다.</p>${[
    ["start_frame", "시작 프레임"],
    ["end_frame", "끝 프레임"],
    ["depth", "Depth 조건"],
    ["pose", "Pose 조건"],
    ["source_video", "원본 영상"],
  ]
    .map(
      ([key, label]) =>
        `<label>${label}</label><select name="ref_${key}"><option value="">미지정</option>${Array.from(
          candidates,
        )
          .map(
            ([id, name]) =>
              `<option value="${esc(id)}" ${refs[key] === id ? "selected" : ""}>${esc(name)}</option>`,
          )
          .join(
            "",
          )}</select><input name="ref_file_${key}" type="file" accept="${key === "source_video" ? ".mp4,.mov,.webm,.mkv" : ".png,.jpg,.jpeg,.webp,.exr"}" aria-label="${label} 파일 업로드" style="margin-top:5px">`,
    )
    .join(
      "",
    )}<label>이전 샷</label><select name="ref_previous_shot"><option value="">미지정</option>${p.shots.map((s) => `<option value="${esc(s.shot_id)}" ${refs.previous_shot === s.shot_id ? "selected" : ""}>${esc(s.title)} (${esc(s.shot_id)})</option>`).join("")}</select></div>`;
}

async function readReferenceFields(form) {
  const refs = JSON.parse(form.get("references"));
  for (const key of [
    "start_frame",
    "end_frame",
    "depth",
    "pose",
    "source_video",
    "previous_shot",
  ]) {
    if (form.has("ref_" + key)) refs[key] = form.get("ref_" + key) || null;
    const file = form.get("ref_file_" + key);
    if (file instanceof File && file.size) {
      const upload = new FormData();
      upload.append("file", file);
      refs[key] = (
        await api("/api/media", { method: "POST", body: upload })
      ).id;
    }
  }
  return refs;
}

function manageScenes() {
  const p = state.project;
  modal(
    `<h2>장면 / 시퀀스</h2><p class="muted small">제작 계층과 장면별 스타일을 편집합니다.</p><div class="actions"><button id="add-sequence">＋ 시퀀스</button><button id="add-scene">＋ 장면</button></div>${p.sequences
      .map(
        (seq) =>
          `<div class="panel" style="margin-top:16px"><div class="row"><h3 class="grow" style="margin:0">${esc(seq.title)}</h3><button class="quiet" data-sequence="${esc(seq.sequence_id)}">편집</button></div>${
            p.scenes
              .filter((s) => s.sequence_id === seq.sequence_id)
              .map(
                (s) =>
                  `<div class="step" style="margin-top:10px"><span class="grow small">${esc(s.title)}<br><span class="muted">${p.shots.filter((sh) => sh.scene_id === s.scene_id).length} shots · ${esc(s.location)}</span></span><button class="quiet" data-scene="${esc(s.scene_id)}">편집</button></div>`,
              )
              .join("") || '<p class="muted small">장면을 추가하세요.</p>'
          }</div>`,
      )
      .join("")}`,
  );
  $("#add-sequence").onclick = () => editSequence();
  $("#add-scene").onclick = () => editScene();
  $("#dialog")
    .querySelectorAll("[data-sequence]")
    .forEach((b) => (b.onclick = () => editSequence(b.dataset.sequence)));
  $("#dialog")
    .querySelectorAll("[data-scene]")
    .forEach((b) => (b.onclick = () => editScene(b.dataset.scene)));
}

function editSequence(id) {
  const p = state.project;
  const seq = p.sequences.find((s) => s.sequence_id === id) || {
    sequence_id: "SEQ_" + crypto.randomUUID().slice(0, 8),
    title: "New sequence",
    style_override: {},
  };
  modal(
    `<h2>${id ? "시퀀스 편집" : "시퀀스 추가"}</h2><form><label>이름</label><input name="title" required value="${esc(seq.title)}"><label>스타일 override (JSON)</label><textarea name="style" class="code" rows="8">${esc(JSON.stringify(seq.style_override, null, 2))}</textarea><div class="dialog-actions"><button type="button" data-close>취소</button><button class="primary">저장</button></div></form>`,
    async (form) => {
      const draft = structuredClone(p),
        next = {
          ...seq,
          title: form.get("title"),
          style_override: JSON.parse(form.get("style")),
        };
      const index = draft.sequences.findIndex((s) => s.sequence_id === id);
      if (index >= 0) draft.sequences[index] = next;
      else draft.sequences.push(next);
      state.project = await api(purl(), { method: "PUT", body: draft });
      $("#dialog").close();
      render();
      manageScenes();
    },
  );
}

function editScene(id) {
  const p = state.project;
  const scene = p.scenes.find((s) => s.scene_id === id) || {
    scene_id: "SC_" + crypto.randomUUID().slice(0, 8),
    sequence_id: p.sequences[0]?.sequence_id,
    title: "New scene",
    script: "",
    location: "",
    emotional_arc: "",
    style_override: {},
  };
  modal(
    `<h2>${id ? "장면 편집" : "장면 추가"}</h2><form><label>이름</label><input name="title" required value="${esc(scene.title)}"><label>시퀀스</label><select name="sequence_id">${p.sequences.map((seq) => `<option value="${esc(seq.sequence_id)}" ${scene.sequence_id === seq.sequence_id ? "selected" : ""}>${esc(seq.title)}</option>`).join("")}</select><label>공간 / 시간</label><input name="location" value="${esc(scene.location)}"><label>감정 변화</label><input name="emotional_arc" value="${esc(scene.emotional_arc)}"><label>장면 시나리오</label><textarea name="script" rows="6">${esc(scene.script)}</textarea><label>스타일 override (JSON)</label><textarea name="style" class="code" rows="6">${esc(JSON.stringify(scene.style_override, null, 2))}</textarea><div class="dialog-actions"><button type="button" data-close>취소</button><button class="primary">저장</button></div></form>`,
    async (form) => {
      const draft = structuredClone(p),
        next = {
          ...scene,
          title: form.get("title"),
          sequence_id: form.get("sequence_id"),
          location: form.get("location"),
          emotional_arc: form.get("emotional_arc"),
          script: form.get("script"),
          style_override: JSON.parse(form.get("style")),
        };
      const index = draft.scenes.findIndex((s) => s.scene_id === id);
      if (index >= 0) draft.scenes[index] = next;
      else draft.scenes.push(next);
      state.project = await api(purl(), { method: "PUT", body: draft });
      $("#dialog").close();
      render();
      manageScenes();
    },
  );
}

function collectAudioEdits() {
  $("#content")
    .querySelectorAll("[data-audio-row]")
    .forEach((row) => {
      const clip = state.project.timeline.audio[Number(row.dataset.audioRow)];
      row.querySelectorAll("[data-audio-field]").forEach((input) => {
        const field = input.dataset.audioField;
        clip[field] = ["label", "kind"].includes(field)
          ? input.value
          : field === "duration" && input.value === ""
            ? null
            : Number(input.value);
      });
    });
}

function renderAudioPanel(collectPicture) {
  const tracks = state.project.timeline.audio;
  $("#content").insertAdjacentHTML(
    "beforeend",
    `<section class="panel" id="audio-panel"><div class="row"><div class="grow"><div class="eyebrow">AUDIO / USER-PROVIDED MEDIA</div><h2>오디오 배치</h2></div><button id="add-audio">＋ 오디오 추가</button></div><p class="muted small">최대 32개 클립. 시작 위치·소스 인점·길이·게인·페이드를 저장한 뒤 MP4 렌더에 반영합니다.</p><div class="table-wrap"><table class="table"><thead><tr><th>LABEL / SOURCE</th><th>START (s)</th><th>TRIM IN (s)</th><th>LENGTH (s)</th><th>GAIN (dB)</th><th>FADE IN / OUT (s)</th><th></th></tr></thead><tbody>${
      tracks
        .map(
          (clip, i) =>
            `<tr data-audio-row="${i}"><td class="title-cell"><input data-audio-field="label" value="${esc(clip.label)}" aria-label="오디오 ${i + 1} 이름"><select data-audio-field="kind" aria-label="오디오 ${i + 1} 종류" style="margin-top:5px">${["dialogue", "sfx", "ambience", "music"].map((kind) => `<option ${clip.kind === kind ? "selected" : ""}>${kind}</option>`).join("")}</select><audio controls preload="metadata" src="${media(clip.media_id)}" aria-label="오디오 ${i + 1} 원본 듣기" style="max-width:180px;height:30px;margin-top:8px"></audio><div class="field-help">원본 파일 미리듣기</div></td>${[
              ["start_seconds", clip.start_seconds, 600],
              ["trim_in", clip.trim_in, 86400],
              ["duration", clip.duration ?? "", 600],
              ["gain_db", clip.gain_db, 12],
            ]
              .map(
                ([key, value, max]) =>
                  `<td><input data-audio-field="${key}" type="number" min="${key === "gain_db" ? -60 : key === "duration" ? 0.01 : 0}" max="${max}" step="0.01" value="${value}" placeholder="소스 끝까지" aria-label="오디오 ${i + 1} ${key}"></td>`,
              )
              .join(
                "",
              )}<td><input data-audio-field="fade_in" type="number" min="0" max="30" step="0.01" value="${clip.fade_in}" aria-label="오디오 ${i + 1} 페이드 인"><input data-audio-field="fade_out" type="number" min="0" max="30" step="0.01" value="${clip.fade_out}" aria-label="오디오 ${i + 1} 페이드 아웃" style="margin-top:5px"></td><td><button class="quiet" data-remove-audio="${i}" aria-label="오디오 ${i + 1} 제거">×</button></td></tr>`,
        )
        .join("") ||
      '<tr><td colspan="7"><span class="muted small">오디오를 등록하면 프리뷰에 함께 믹싱합니다. 등록하지 않으면 무음으로 내보냅니다.</span></td></tr>'
    }</tbody></table></div><p class="field-help">각 클립은 선택한 첫 번째 오디오 스트림을 사용합니다. 최종 믹스는 AAC, 48 kHz, stereo이며 피크 리미터를 적용합니다. 소스 영상 자체의 소리는 오디오 클립으로 등록한 경우에만 사용합니다.</p></section>`,
  );
  const notice = $("#content .notice");
  if (notice)
    notice.textContent =
      "MP4는 1280×720 편집 확인용입니다. 등록한 오디오는 트림·게인·페이드와 시작 위치를 반영해 믹싱하며, 오디오가 없으면 무음입니다. OTIO의 게인·페이드는 P201 메타데이터로 보존됩니다.";
  bind("add-audio", async () => {
    collectPicture();
    if (state.dirty) await saveProject();
    importAudio();
  });
  $("#content")
    .querySelectorAll("[data-remove-audio]")
    .forEach(
      (button) =>
        (button.onclick = () => {
          collectPicture();
          state.project.timeline.audio.splice(
            Number(button.dataset.removeAudio),
            1,
          );
          markDirty();
          renderTimeline();
        }),
    );
}

function importAudio() {
  const candidates = new Map();
  state.project.assets
    .filter((a) => a.kind === "audio")
    .forEach((a) =>
      a.references.forEach((id, i) =>
        candidates.set(id, `${a.name} / ${i + 1}`),
      ),
    );
  state.project.takes
    .filter((t) => t.mime_type?.startsWith("video/"))
    .forEach((t) => candidates.set(t.media_id, t.label));
  modal(
    `<h2>오디오 추가</h2><p class="muted small">사용자가 보유한 파일을 가져옵니다. 음성·효과음·음악을 자동 생성하지 않습니다.</p><form><label>새 파일</label><input name="audio_file" type="file" accept=".wav,.mp3,.ogg,.flac,.m4a,.aac,.mp4,.mov,.webm"><label>또는 기존 오디오 자산 / 영상</label><select name="existing_media"><option value="">선택 안 함</option>${Array.from(
      candidates,
    )
      .map(([id, name]) => `<option value="${esc(id)}">${esc(name)}</option>`)
      .join(
        "",
      )}</select><label>이름 (비우면 파일명)</label><input name="label"><label>종류</label><select name="kind">${["dialogue", "sfx", "ambience", "music"].map((k) => `<option>${k}</option>`).join("")}</select><div class="fields">${[
      ["start_seconds", "시작 위치 (초)", 0, 0],
      ["trim_in", "소스 인점 (초)", 0, 0],
      ["duration", "길이 (초, 비우면 소스 끝까지)", "", 0.01],
      ["gain_db", "게인 (dB)", 0, -60],
      ["fade_in", "페이드 인 (초)", 0, 0],
      ["fade_out", "페이드 아웃 (초)", 0, 0],
    ]
      .map(
        ([key, label, value, min]) =>
          `<div><label>${label}</label><input name="${key}" type="number" min="${min}" max="${key === "gain_db" ? 12 : key === "trim_in" ? 86400 : key.startsWith("fade") ? 30 : 600}" step="0.01" value="${value}"></div>`,
      )
      .join(
        "",
      )}</div><div class="dialog-actions"><button type="button" data-close>취소</button><button class="primary">파일 확인 후 추가</button></div></form>`,
    async (form) => {
      let mediaId = form.get("existing_media");
      const file = form.get("audio_file");
      if (file instanceof File && file.size) {
        const upload = new FormData();
        upload.append("file", file);
        mediaId = (await api("/api/media", { method: "POST", body: upload }))
          .id;
      }
      if (!mediaId) throw Error("새 파일 또는 기존 오디오 자산을 선택하세요");
      const info = await api(`/api/media/${mediaId}/audio-info`);
      const audio = {
        media_id: mediaId,
        label: form.get("label") || info.filename,
        kind: form.get("kind"),
        duration:
          form.get("duration") === "" ? null : Number(form.get("duration")),
      };
      for (const key of [
        "start_seconds",
        "trim_in",
        "gain_db",
        "fade_in",
        "fade_out",
      ])
        audio[key] = Number(form.get(key));
      state.project = await api(purl("/audio"), {
        method: "POST",
        body: { audio, revision: state.project.revision },
      });
      $("#dialog").close();
      render();
      toast("오디오 스트림을 확인하고 추가했습니다");
    },
  );
}

async function renderBlenderSettings() {
  const config = await api("/api/settings/blender");
  if (state.tab !== "Settings" || $("#blender-settings")) return;
  $("#content .page-top").insertAdjacentHTML(
    "afterend",
    `<section class="panel" id="blender-settings" data-settings-group="blender"><div class="eyebrow">OPTIONAL / BLENDER PREVIS</div><h2>3D 카메라와 제어 패스</h2><p class="muted small">설치된 Blender를 별도 프로세스로 실행합니다. 기본 도형 환경·인물 블록아웃을 렌더하고 RGB, 멀티레이어 EXR, 카메라 정보와 .blend를 자산으로 등록합니다.</p><label>Blender 실행파일 경로</label><input id="blender-executable" value="${esc(config.executable || "")}" placeholder="Blender가 없으면 작업 ZIP을 다른 컴퓨터에서 실행하세요"><div class="fields">${[
      ["width", "너비 (px)", config.width, 256, 1280],
      ["samples", "Cycles CPU samples", config.samples, 1, 32],
      ["frames", "샘플 시점 수", config.frames, 1, 8],
      ["timeout", "시간 제한 (초)", config.timeout, 30, 600],
    ]
      .map(
        ([key, label, value, min, max]) =>
          `<div><label>${label}</label><input id="blender-${key}" type="number" min="${min}" max="${max}" value="${value}"></div>`,
      )
      .join(
        "",
      )}</div><div class="actions" style="margin-top:18px"><button class="primary" id="save-blender">Blender 설정 저장</button><button id="test-blender">설치 확인</button></div><p class="field-help" id="blender-result">Blender 5.1에서 검증. 설치되지 않아도 샷 보드의 Blender 작업 ZIP을 다른 컴퓨터로 옮겨 실행할 수 있습니다.</p><div class="notice">도형 기반 previs이며 실제 캐릭터 외형이나 최종 AI 영상이 아닙니다. Pose·리깅은 제공하지 않습니다. EXR의 Depth/Normal/Object Index는 사용하는 모델에 맞게 추출·정규화해야 합니다. 후보 수와 관계없이 제어 팩 1개를 만들며, 샘플 시점 수로 프레임을 선택합니다.</div></section>`,
  );
  const values = () => ({
    executable: $("#blender-executable").value || null,
    ...Object.fromEntries(
      ["width", "samples", "frames", "timeout"].map((key) => [
        key,
        Number($("#blender-" + key).value),
      ]),
    ),
  });
  bind("save-blender", async () => {
    await api("/api/settings/blender", { method: "PUT", body: values() });
    state.settingsDirty.delete("blender");
    state.dirty = state.settingsDirty.size > 0;
    toast("Blender 설정을 저장했습니다");
  });
  bind("test-blender", async () => {
    const result = await api("/api/settings/blender/test", {
      method: "POST",
      body: values(),
    });
    $("#blender-result").textContent =
      result.version + " · " + result.executable;
    toast("Blender 실행파일을 확인했습니다");
  });
  associateLabels($("#blender-settings"));
}

async function showAssetFiles(assetId) {
  const asset = state.project.assets.find(
    (asset) => asset.asset_id === assetId,
  );
  const files = await Promise.all(
    asset.references.map((id) => api(`/api/media/${id}/info`)),
  );
  modal(
    `<h2>${esc(asset.name)}</h2><p class="muted small">역할별 파일과 원본을 확인합니다.</p><div class="table-wrap"><table class="table"><thead><tr><th>ROLE</th><th>FILE</th><th>SIZE</th></tr></thead><tbody>${files.map((info) => `<tr><td>${esc(asset.reference_roles?.[info.id] || "reference")}</td><td><a href="${media(info.id)}" target="_blank" rel="noopener">${esc(info.filename)} ↗</a></td><td>${(info.size / 1024).toFixed(1)} KiB</td></tr>`).join("")}</tbody></table></div>`,
  );
}
