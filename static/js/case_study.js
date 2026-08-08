// WorldCorner case study — draggable good-vs-failure comparison viewer.
// Plain JS, no dependencies. Renders into #cs-stage / #cs-caption / #cs-thumbs.
//
// 换素材只需要改下面的 SCENES：每个场景给一张缩略图 + 一个 good / 一个 bad。
// 路径以 .mp4 / .webm / .mov 结尾时自动按循环静音视频渲染，其它按静态图渲染，
// 两者可以随时互换，不用动下面的代码。视频建议同长度、同起止时刻，便于对齐。

(function () {
  'use strict';

  const DIR = 'static/images/case_study/';

  // 场景由 `python -m mcp.case_study` 生成（manual_case_picker 仓库），素材取自
  // final_results/_selected/ 里带备注的导出：备注即场景名，备注里点名的模型作为
  // failure 一侧，good 一侧取同场景中对抗车零漏检、subject fidelity 最高的模型。
  // 两段片子已按末帧对齐重采样到同帧数同帧率，wipe 才对得上。
  // code / dim / mode / headline 是对备注的机器解读，按需手改；重跑生成器会覆盖。
  const SCENES = [
    {
      name: "adv_vehicle_missing_distt",
      code: "E1",
      dim: "e",
      mode: "Progression correctness",
      headline: "The adversarial vehicle is never generated",
      caption: "One control condition, Ego as attacker, rendered by two models. Left: OpenDWM. Right: DiST-T. The green box is the adversarial vehicle the control condition specifies, drawn on every frame. The benchmark's 3D detector finds nothing there at any of the three scored key frames.",
      thumb: DIR + "scene0018_other2gt_thumb.jpg",
      good: { src: DIR + "scene0018_other2gt_good.mp4", model: "OpenDWM" },
      bad: { src: DIR + "scene0018_other2gt_bad.mp4", model: "DiST-T" }
    },
    {
      name: "fail_all",
      code: "E1",
      dim: "e",
      mode: "Progression correctness",
      headline: "No model reproduces this event faithfully",
      caption: "One control condition, Other as attacker, rendered by two models. Left: X-Scene. Right: DiST-T. The green box is the adversarial vehicle the control condition specifies, drawn on every frame. The benchmark's 3D detector finds nothing there at any of the three scored key frames.",
      thumb: DIR + "scene0104_ego2gt_thumb.jpg",
      good: { src: DIR + "scene0104_ego2gt_good.mp4", model: "X-Scene" },
      bad: { src: DIR + "scene0104_ego2gt_bad.mp4", model: "DiST-T" }
    },
    {
      name: "fail_to_behave_2_distt",
      code: "E1",
      dim: "e",
      mode: "Progression correctness",
      headline: "The specified manoeuvre is never performed",
      caption: "One control condition, Other as attacker, rendered by two models. Left: X-Scene. Right: DiST-T. The green box is the adversarial vehicle the control condition specifies, drawn on every frame. The benchmark's 3D detector loses it at 2 of the three scored key frames.",
      thumb: DIR + "scene0103_ego2gt_thumb.jpg",
      good: { src: DIR + "scene0103_ego2gt_good.mp4", model: "X-Scene" },
      bad: { src: DIR + "scene0103_ego2gt_bad.mp4", model: "DiST-T" }
    },
    {
      name: "fail_to_behave_distt",
      code: "E1",
      dim: "e",
      mode: "Progression correctness",
      headline: "The specified manoeuvre is never performed",
      caption: "One control condition, Other as attacker, rendered by two models. Left: X-Scene. Right: DiST-T. The green box is the adversarial vehicle the control condition specifies, drawn on every frame. The benchmark's 3D detector loses it at 2 of the three scored key frames.",
      thumb: DIR + "scene0035_ego2gt_thumb.jpg",
      good: { src: DIR + "scene0035_ego2gt_good.mp4", model: "X-Scene" },
      bad: { src: DIR + "scene0035_ego2gt_bad.mp4", model: "DiST-T" }
    },
    {
      name: "id_change_mdv2",
      code: "G2",
      dim: "g",
      mode: "Subject coherence",
      headline: "The vehicle's identity switches mid-sequence",
      caption: "One control condition, Ego as attacker, rendered by two models. Left: OpenDWM. Right: MagicDrive-V2. The green box is the adversarial vehicle the control condition specifies, drawn on every frame. The vehicle drops out of the benchmark's scoring altogether.",
      thumb: DIR + "scene0103_other2gt_thumb.jpg",
      good: { src: DIR + "scene0103_other2gt_good.mp4", model: "OpenDWM" },
      bad: { src: DIR + "scene0103_other2gt_bad.mp4", model: "MagicDrive-V2" }
    },
    {
      name: "vehicle_collapse_mdvid__wrong_position_distt",
      code: "G1",
      dim: "g",
      mode: "Subject fidelity",
      headline: "The critical vehicle collapses into texture",
      caption: "One control condition, Other as attacker, rendered by two models. Left: MagicDrive-V2. Right: MagicDrive. The green box is the adversarial vehicle the control condition specifies, drawn on every frame. The benchmark's 3D detector loses it at 1 of the three scored key frames.",
      thumb: DIR + "scene0018_ego2gt_thumb.jpg",
      good: { src: DIR + "scene0018_ego2gt_good.mp4", model: "MagicDrive-V2" },
      bad: { src: DIR + "scene0018_ego2gt_bad.mp4", model: "MagicDrive" }
    },
    {
      name: "vehicle_missing_mdv2",
      code: "E1",
      dim: "e",
      mode: "Progression correctness",
      headline: "The critical vehicle is never generated",
      caption: "One control condition, Ego as attacker, rendered by two models. Left: OpenDWM. Right: MagicDrive-V2. The green box is the adversarial vehicle the control condition specifies, drawn on every frame. The benchmark's 3D detector loses it at 1 of the three scored key frames.",
      thumb: DIR + "scene0038_other2gt_thumb.jpg",
      good: { src: DIR + "scene0038_other2gt_good.mp4", model: "OpenDWM" },
      bad: { src: DIR + "scene0038_other2gt_bad.mp4", model: "MagicDrive-V2" }
    }
  ];

  const DIM_COLOR = { g: '--wc-g', c: '--wc-c', e: '--wc-e', u: '--wc-u' };

  const state = { index: 0, split: 50, dragging: false, paused: false };
  let stage = null;      // #cs-stage
  let clips = [];        // the <video> elements of the active scene, for playback sync

  const isVideo = src => /\.(mp4|webm|mov|m4v)(\?.*)?$/i.test(src);

  function media(spec, alt) {
    let node;
    if (isVideo(spec.src)) {
      node = document.createElement('video');
      node.muted = true;
      node.loop = true;
      node.autoplay = true;
      node.playsInline = true;
      node.preload = 'auto';
      node.setAttribute('muted', '');
      node.setAttribute('playsinline', '');
      if (spec.poster) node.poster = spec.poster;
      clips.push(node);
    } else {
      node = document.createElement('img');
      node.alt = alt;
      node.loading = 'lazy';
    }
    // Missing file: keep the layout and say which path is absent instead of showing a broken icon.
    node.onerror = function () {
      const layer = node.parentElement;
      if (!layer) return;
      layer.classList.add('is-missing');
      layer.innerHTML = '<div class="cs-missing"><i class="fas fa-image"></i><span>' + spec.src + '</span></div>';
    };
    node.src = spec.src;
    return node;
  }

  function layer(cls, spec, alt) {
    const div = document.createElement('div');
    div.className = 'cs-layer ' + cls;
    div.appendChild(media(spec, alt));
    return div;
  }

  function badge(cls, text, model) {
    const div = document.createElement('div');
    div.className = 'cs-badge ' + cls;
    div.innerHTML = '<span class="cs-dot"></span>' + text +
      (model ? '<span class="cs-badge-model">' + model + '</span>' : '');
    return div;
  }

  // ---------------- playback ----------------

  // The two clips are independent <video> elements; nudge the follower back whenever it drifts.
  function syncClips() {
    if (clips.length < 2) return;
    const lead = clips[0];
    lead.addEventListener('timeupdate', function () {
      for (let i = 1; i < clips.length; i++) {
        if (Math.abs(clips[i].currentTime - lead.currentTime) > 0.15) {
          clips[i].currentTime = lead.currentTime;
        }
      }
    });
  }

  function playAll() {
    clips.forEach(v => { const p = v.play(); if (p && p.catch) p.catch(() => {}); });
  }

  function pauseAll() {
    clips.forEach(v => v.pause());
  }

  function setPaused(paused) {
    state.paused = paused;
    if (paused) pauseAll(); else playAll();
    const btn = stage.querySelector('.cs-playbtn');
    if (btn) {
      btn.innerHTML = '<i class="fas ' + (paused ? 'fa-play' : 'fa-pause') + '"></i>';
      btn.setAttribute('aria-label', paused ? 'Play both clips' : 'Pause both clips');
    }
  }

  // ---------------- the wipe ----------------

  function setSplit(pct) {
    state.split = Math.max(0, Math.min(100, pct));
    stage.style.setProperty('--cs-split', state.split + '%');
    stage.setAttribute('aria-valuenow', Math.round(state.split));
    // Fade each label out once the wipe has all but swallowed its side.
    stage.querySelector('.cs-badge-good').classList.toggle('is-hidden', state.split < 14);
    stage.querySelector('.cs-badge-bad').classList.toggle('is-hidden', state.split > 86);
  }

  function splitFromEvent(ev) {
    const r = stage.getBoundingClientRect();
    return ((ev.clientX - r.left) / r.width) * 100;
  }

  function bindDrag() {
    const start = function (ev) {
      state.dragging = true;
      stage.classList.add('is-dragging');
      try { stage.setPointerCapture(ev.pointerId); } catch (e) { /* capture is a nicety */ }
      setSplit(splitFromEvent(ev));
      ev.preventDefault();
    };
    const move = function (ev) {
      if (!state.dragging) return;
      setSplit(splitFromEvent(ev));
    };
    const end = function (ev) {
      if (!state.dragging) return;
      state.dragging = false;
      stage.classList.remove('is-dragging');
      try { stage.releasePointerCapture(ev.pointerId); } catch (e) { /* never captured */ }
    };
    stage.addEventListener('pointerdown', start);
    stage.addEventListener('pointermove', move);
    stage.addEventListener('pointerup', end);
    stage.addEventListener('pointercancel', end);

    stage.addEventListener('keydown', function (ev) {
      const step = ev.shiftKey ? 10 : 2;
      if (ev.key === 'ArrowLeft') setSplit(state.split - step);
      else if (ev.key === 'ArrowRight') setSplit(state.split + step);
      else if (ev.key === 'Home') setSplit(0);
      else if (ev.key === 'End') setSplit(100);
      else return;
      ev.preventDefault();
    });
  }

  // ---------------- rendering ----------------

  function renderStage() {
    const s = SCENES[state.index];
    clips = [];
    stage.innerHTML = '';
    stage.setAttribute('role', 'slider');
    stage.setAttribute('tabindex', '0');
    stage.setAttribute('aria-valuemin', '0');
    stage.setAttribute('aria-valuemax', '100');
    stage.setAttribute('aria-label', s.name + ': drag to wipe between the good case and the failure case');

    stage.appendChild(layer('cs-layer-good', s.good, s.name + ' — good case'));
    stage.appendChild(layer('cs-layer-bad', s.bad, s.name + ' — failure case'));
    stage.appendChild(badge('cs-badge-good', 'Good Case', s.good.model));
    stage.appendChild(badge('cs-badge-bad', 'Failure Case', s.bad.model));

    const divider = document.createElement('div');
    divider.className = 'cs-divider';
    divider.innerHTML = '<span class="cs-handle" aria-hidden="true">' +
      '<i class="fas fa-chevron-left"></i><i class="fas fa-chevron-right"></i></span>';
    stage.appendChild(divider);

    if (clips.length) {
      const btn = document.createElement('button');
      btn.className = 'cs-playbtn';
      btn.type = 'button';
      // The button sits inside the drag surface, so keep its clicks to itself.
      btn.addEventListener('pointerdown', ev => ev.stopPropagation());
      btn.addEventListener('click', () => setPaused(!state.paused));
      stage.appendChild(btn);
      syncClips();
      setPaused(state.paused);
    }

    setSplit(state.split);
  }

  function renderCaption() {
    const s = SCENES[state.index];
    const color = 'var(' + (DIM_COLOR[s.dim] || '--wc-blue') + ')';
    document.getElementById('cs-caption').innerHTML =
      '<div class="cs-cap-head">' +
        '<span class="cs-chip" style="background:' + color + '">' + s.code + '</span>' +
        '<span class="cs-cap-mode">' + s.mode + '</span>' +
        '<span class="cs-cap-title">' + s.headline + '</span>' +
      '</div>' +
      '<p class="cs-cap-body">' + s.caption + '</p>';
  }

  function renderThumbs() {
    const wrap = document.getElementById('cs-thumbs');
    wrap.innerHTML = '';
    SCENES.forEach(function (s, i) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'cs-thumb' + (i === state.index ? ' is-active' : '');
      btn.setAttribute('aria-pressed', i === state.index ? 'true' : 'false');
      btn.innerHTML =
        '<img src="' + s.thumb + '" alt="' + s.name + ' thumbnail" loading="lazy" ' +
             'onerror="this.style.visibility=\'hidden\'">' +
        '<div class="cs-thumb-name">' + s.name + '</div>' +
        '<div class="cs-thumb-mode">' + s.code + ' · ' + s.mode + '</div>';
      btn.onclick = function () { select(i); };
      wrap.appendChild(btn);
    });
  }

  function select(i) {
    if (i === state.index) return;
    state.index = i;
    // Recenter: carrying a wipe parked at 0/100% into a new scene would hide one of its two clips.
    state.split = 50;
    renderStage();
    renderCaption();
    renderThumbs();
  }

  document.addEventListener('DOMContentLoaded', function () {
    stage = document.getElementById('cs-stage');
    if (!stage || !SCENES.length) return;

    renderStage();
    renderCaption();
    renderThumbs();
    bindDrag();

    // Don't burn cycles decoding video that is scrolled off-screen.
    if ('IntersectionObserver' in window) {
      new IntersectionObserver(function (entries) {
        entries.forEach(function (e) {
          if (state.paused) return;
          if (e.isIntersecting) playAll(); else pauseAll();
        });
      }, { threshold: 0.15 }).observe(stage);
    }
  });
})();
