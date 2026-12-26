"use strict";
(function (root) {
  const escape = (value) =>
    String(value ?? "").replace(
      /[&<>"']/g,
      (c) =>
        ({
          "&": "&amp;",
          "<": "&lt;",
          ">": "&gt;",
          '"': "&quot;",
          "'": "&#39;",
        })[c],
    );

  function rangeFor(sources, fallback) {
    const videos = sources.filter((source) => source.video);
    if (!videos.length)
      return { ready: true, duration: fallback, stills: true };
    if (
      videos.some(
        (source) => !Number.isFinite(source.offset) || source.offset < 0,
      )
    )
      return {
        ready: false,
        duration: 0,
        error: "인점은 0 이상의 유한한 숫자여야 합니다.",
      };
    if (
      videos.some(
        (source) => !Number.isFinite(source.duration) || source.duration <= 0,
      )
    )
      return { ready: false, duration: 0 };
    if (videos.some((source) => source.offset >= source.duration))
      return {
        ready: false,
        duration: 0,
        error: "인점은 해당 영상의 길이보다 작아야 합니다.",
      };
    return {
      ready: true,
      duration: Math.min(
        ...videos.map((source) => source.duration - source.offset),
      ),
      stills: false,
    };
  }

  function open(options) {
    const { takes, shot, mediaUrl, modal, onReview, setCleanup } = options;
    if (takes.length < 2)
      throw Error("같은 샷의 테이크가 2개 이상 필요합니다.");
    const first =
      takes.find((take) => take.take_id === shot.approved_take_id) || takes[0];
    const second = takes.find((take) => take.take_id !== first.take_id);
    document
      .querySelectorAll("#content video")
      .forEach((video) => video.pause());
    const selected = { A: first.take_id, B: second.take_id };
    const select = (side) =>
      `<label>${side} 테이크</label><select id="compare-${side}">${takes.map((take) => `<option value="${escape(take.take_id)}" ${take.take_id === selected[side] ? "selected" : ""}>${escape(take.label)} · ${escape(take.take_id.slice(-6))}</option>`).join("")}</select>`;
    modal(
      `<h2>A/B 테이크 비교</h2><p class="muted small">${escape(shot.title)} · 소리는 끈 상태로 비교합니다. 브라우저 시간 동기화이며 디코더의 프레임 정밀도를 보장하지 않습니다.</p><div class="compare-grid">${["A", "B"].map((side) => `<section>${select(side)}<div id="compare-view-${side}"></div><label>${side} 비교 인점 (초)</label><input id="compare-offset-${side}" type="number" value="0" min="0" step="0.01"></section>`).join("")}</div><div class="compare-controls"><div class="actions"><button id="compare-play">재생</button><button id="compare-prev">← 1/FPS</button><button id="compare-next">1/FPS →</button><label for="compare-speed">속도</label><select id="compare-speed"><option value="0.5">0.5×</option><option value="1" selected>1×</option></select><span id="compare-time" class="muted small"></span></div><label for="compare-seek">공통 비교 시간 (초)</label><input id="compare-seek" type="range" min="0" max="1" value="0" step="0.01"><p id="compare-status" class="field-help" role="status">미디어를 읽는 중입니다.</p></div>`,
    );
    const dialog = document.querySelector("#dialog");
    dialog.classList.add("compare-dialog");
    dialog
      .querySelector(".compare-grid")
      .before(dialog.querySelector(".compare-controls"));
    const find = (id) => dialog.querySelector("#compare-" + id);
    let media = [],
      duration = 0,
      time = 0,
      playing = false,
      frame = 0;
    let disposed = false,
      serial = 0,
      generation = 0,
      valid = false,
      stills = false;
    let baseTime = 0,
      clockStart = 0;
    const speed = () => Number(find("speed").value);
    const videos = () => media.filter((item) => item.video);
    const displayTime = () => {
      find("seek").value = String(time);
      find("time").textContent = `${time.toFixed(2)} / ${duration.toFixed(2)}s`;
      media.forEach((item) => {
        const label = find("source-time-" + item.side);
        if (label)
          label.textContent = item.video
            ? `소스 ${(item.offset + time).toFixed(2)}s`
            : "정지 이미지";
      });
    };
    const pause = () => {
      serial++;
      playing = false;
      cancelAnimationFrame(frame);
      videos().forEach((item) => item.element.pause());
      find("play").textContent = "재생";
    };
    const align = (force = false) =>
      videos().forEach((item) => {
        if (item.element.readyState < 1) return;
        const target = Math.max(
          0,
          Math.min(item.element.duration - 0.001, item.offset + time),
        );
        if (force || Math.abs(item.element.currentTime - target) > 0.08)
          item.element.currentTime = target;
      });
    const seek = (value) => {
      pause();
      time = Math.max(0, Math.min(duration, value));
      align(true);
      displayTime();
    };
    const refresh = () => {
      if (disposed) return;
      media.forEach((item) => {
        item.offset = Number(find("offset-" + item.side).value);
        item.duration = item.video ? item.element.duration : null;
      });
      const result = rangeFor(media, shot.duration);
      valid = result.ready && !media.some((item) => item.failed);
      stills = result.stills;
      duration = valid ? result.duration : 0;
      find("seek").max = String(duration || 1);
      ["play", "prev", "next", "seek", "speed"].forEach((id) => {
        find(id).disabled = !valid || stills;
      });
      find("status").textContent = media.some((item) => item.failed)
        ? "이 미디어를 브라우저에서 읽지 못했습니다. 원본 파일과 코덱을 확인하세요."
        : result.error ||
          (!valid
            ? "영상 메타데이터를 읽는 중입니다."
            : stills
              ? "두 정지 이미지를 비교합니다."
              : `공통 비교 구간 ${duration.toFixed(2)}초 · 인점과 재생 위치는 파일이나 타임라인을 변경하지 않습니다.`);
      seek(Math.min(time, duration));
    };
    const draw = () => {
      pause();
      const ticket = ++generation;
      media = [];
      ["A", "B"].forEach((side) => {
        const take = takes.find((item) => item.take_id === selected[side]);
        const video =
          take.mime_type?.startsWith("video/") ||
          /\.(mp4|mov|webm|mkv)$/i.test(take.label);
        find("view-" + side).innerHTML =
          `<div class="compare-media">${video ? `<video muted playsinline preload="metadata" aria-label="${side} 영상" src="${mediaUrl(take.media_id)}"></video>` : `<img alt="${side} ${escape(take.label)}" src="${mediaUrl(take.media_id)}">`}</div><div class="row"><span id="compare-source-time-${side}" class="muted small grow"></span><a href="${mediaUrl(take.media_id)}" target="_blank" rel="noopener">원본 ↗</a></div><p class="field-help">${escape(take.take_id)} · ${take.seed == null ? "manual" : `seed ${take.seed}`} · ${escape(take.provider)}</p><details><summary>프롬프트</summary><div class="code">${escape(take.prompt || "기록된 프롬프트 없음")}</div></details><div class="actions" style="margin-top:10px"><button data-compare-review="approve">${side} 최종 승인</button><button data-compare-review="revise">${side} 수정 요청</button></div>`;
        const element = find("view-" + side).querySelector(
          video ? "video" : "img",
        );
        const item = {
          side,
          element,
          video,
          offset: 0,
          duration: null,
          failed: false,
        };
        media.push(item);
        if (video) element.muted = true;
        element.addEventListener("loadedmetadata", () => {
          if (generation === ticket) refresh();
        });
        element.addEventListener("error", () => {
          if (generation === ticket) {
            item.failed = true;
            refresh();
          }
        });
        find("offset-" + side).disabled = !video;
        find("offset-" + side).value = "0";
        find("view-" + side)
          .querySelectorAll("[data-compare-review]")
          .forEach((button) => {
            button.onclick = () =>
              onReview(take.take_id, button.dataset.compareReview);
          });
      });
      time = 0;
      refresh();
    };
    const tick = (now) => {
      if (!playing || disposed) return;
      time = Math.min(
        duration,
        baseTime + ((now - clockStart) / 1000) * speed(),
      );
      align();
      displayTime();
      if (time >= duration || videos().some((item) => item.element.ended)) {
        pause();
        return;
      }
      frame = requestAnimationFrame(tick);
    };
    find("play").onclick = async () => {
      if (playing) {
        pause();
        return;
      }
      if (!valid || stills) return;
      if (time >= duration - 0.01) seek(0);
      align(true);
      const ticket = ++serial;
      const playbackMedia = videos();
      playing = true;
      find("play").textContent = "일시정지";
      try {
        await Promise.all(
          playbackMedia.map((item) => {
            item.element.playbackRate = speed();
            return item.element.play();
          }),
        );
      } catch {
        if (!disposed && ticket === serial) {
          pause();
          find("status").textContent =
            "재생을 시작하지 못했습니다. 브라우저 코덱 지원과 파일 상태를 확인하세요.";
        }
        return;
      }
      if (disposed || ticket !== serial) {
        playbackMedia.forEach((item) => item.element.pause());
        return;
      }
      align(true);
      baseTime = time;
      clockStart = performance.now();
      frame = requestAnimationFrame(tick);
    };
    find("prev").onclick = () => seek(time - 1 / shot.fps);
    find("next").onclick = () => seek(time + 1 / shot.fps);
    find("seek").oninput = () => seek(Number(find("seek").value));
    find("speed").onchange = () => pause();
    ["A", "B"].forEach((side) => {
      find(side).onchange = () => {
        const value = find(side).value;
        if (value === selected[side === "A" ? "B" : "A"]) {
          find(side).value = selected[side];
          find("status").textContent = "서로 다른 테이크를 선택하세요.";
          return;
        }
        selected[side] = value;
        draw();
      };
      find("offset-" + side).onchange = refresh;
    });
    setCleanup(() => {
      pause();
      disposed = true;
      generation++;
      media.forEach((item) => {
        if (item.video) {
          item.element.removeAttribute("src");
          item.element.load();
        }
      });
    });
    draw();
  }
  const api = { open, rangeFor };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.P201Compare = api;
})(typeof window !== "undefined" ? window : globalThis);
