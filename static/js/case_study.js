// WorldCorner case study — draggable good-vs-failure comparison viewer.
// Plain JS, no dependencies. Builds one player per failure mode into #cs-sections.
//
// 换素材只需要改下面的 SECTIONS：每个 failure mode 一组，组里每个场景给一张缩略图
// + 一个 good / 一个 bad。路径以 .mp4 / .webm / .mov 结尾时自动按循环静音视频渲染，
// 其它按静态图渲染，两者可以随时互换，不用动下面的代码。

(function () {
  'use strict';

  const DIR = 'static/images/case_study/';

  // 由 `python -m mcp.case_study` 生成（manual_case_picker 仓库）。分组和 good/bad
  // 模型是人工编排的，写在生成器的 SECTIONS 里 —— 这里的 failure mode 是视觉现象，
  // 检测指标对它们可能毫无反应，所以页面不提任何指标。两段片子已按末帧对齐重采样到
  // 同帧数同帧率，wipe 才对得上。
  const SECTIONS = [
    {
      name: "Vehicle Collapse",
      scenes: [
        {
          label: "Scene 1",
          thumb: DIR + "scene-0104_31__adv_13__ego2gt__opendwm_vs_x-scene_thumb.jpg",
          good: { src: DIR + "scene-0104_31__adv_13__ego2gt__opendwm_vs_x-scene_good.mp4" },
          bad: { src: DIR + "scene-0104_31__adv_13__ego2gt__opendwm_vs_x-scene_bad.mp4" }
        },
        {
          label: "Scene 2",
          thumb: DIR + "scene-0018_31__adv_8__ego2gt__opendwm_vs_magicdrive-video_thumb.jpg",
          good: { src: DIR + "scene-0018_31__adv_8__ego2gt__opendwm_vs_magicdrive-video_good.mp4" },
          bad: { src: DIR + "scene-0018_31__adv_8__ego2gt__opendwm_vs_magicdrive-video_bad.mp4" }
        }
      ]
    },
    {
      name: "Adv. Vehicle Missing",
      scenes: [
        {
          label: "Scene 1",
          thumb: DIR + "scene-0018_31__adv_6__other2gt__opendwm_vs_dist-t_thumb.jpg",
          good: { src: DIR + "scene-0018_31__adv_6__other2gt__opendwm_vs_dist-t_good.mp4" },
          bad: { src: DIR + "scene-0018_31__adv_6__other2gt__opendwm_vs_dist-t_bad.mp4" }
        },
        {
          label: "Scene 2",
          thumb: DIR + "scene-0103_31__adv_4__other2gt__opendwm_vs_dist-t_thumb.jpg",
          good: { src: DIR + "scene-0103_31__adv_4__other2gt__opendwm_vs_dist-t_good.mp4" },
          bad: { src: DIR + "scene-0103_31__adv_4__other2gt__opendwm_vs_dist-t_bad.mp4" }
        }
      ]
    },
    {
      name: "Fail to Behave",
      scenes: [
        {
          label: "Scene 1",
          thumb: DIR + "scene-0103_31__adv_3__ego2gt__opendwm_vs_magicdrive-video_thumb.jpg",
          good: { src: DIR + "scene-0103_31__adv_3__ego2gt__opendwm_vs_magicdrive-video_good.mp4" },
          bad: { src: DIR + "scene-0103_31__adv_3__ego2gt__opendwm_vs_magicdrive-video_bad.mp4" }
        },
        {
          label: "Scene 2",
          thumb: DIR + "scene-0035_31__adv_7__ego2gt__opendwm_vs_dist-t_thumb.jpg",
          good: { src: DIR + "scene-0035_31__adv_7__ego2gt__opendwm_vs_dist-t_good.mp4" },
          bad: { src: DIR + "scene-0035_31__adv_7__ego2gt__opendwm_vs_dist-t_bad.mp4" }
        }
      ]
    },
    {
      name: "Inconsistent ID",
      scenes: [
        {
          label: "Scene 1",
          thumb: DIR + "scene-0103_31__adv_4__other2gt__opendwm_vs_magicdrive-v2_thumb.jpg",
          good: { src: DIR + "scene-0103_31__adv_4__other2gt__opendwm_vs_magicdrive-v2_good.mp4" },
          bad: { src: DIR + "scene-0103_31__adv_4__other2gt__opendwm_vs_magicdrive-v2_bad.mp4" }
        }
      ]
    }
  ];

  const isVideo = src => /\.(mp4|webm|mov|m4v)(\?.*)?$/i.test(src);

  // Every failure mode gets its own player, so the viewer is built per section
  // rather than as one module-level singleton: state, clips, the drag binding
  // and the visibility observer all belong to a single stage.
  function makeViewer(section, mount) {
    const state = { index: 0, split: 50, dragging: false, paused: false };
    let clips = [];        // the <video> elements of the active scene, for playback sync

    const wrap = document.createElement('section');
    wrap.className = 'cs-section';
    wrap.innerHTML =
      '<div class="cs-section-head">' +
        '<h3 class="cs-group-name"></h3>' +
        '<span class="cs-hint"><i class="fas fa-arrows-alt-h"></i>&nbsp; drag to compare, or focus the frame and use &larr;/&rarr;</span>' +
      '</div>' +
      '<div class="cs-stage"></div>' +
      '<div class="cs-group-scenes"></div>';
    wrap.querySelector('.cs-group-name').textContent = section.name;
    const stage = wrap.querySelector('.cs-stage');
    const thumbs = wrap.querySelector('.cs-group-scenes');
    mount.appendChild(wrap);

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

    function badge(cls, text) {
      const div = document.createElement('div');
      div.className = 'cs-badge ' + cls;
      div.innerHTML = '<span class="cs-dot"></span>' + text;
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
      const s = section.scenes[state.index];
      clips = [];
      stage.innerHTML = '';
      stage.setAttribute('role', 'slider');
      stage.setAttribute('tabindex', '0');
      stage.setAttribute('aria-valuemin', '0');
      stage.setAttribute('aria-valuemax', '100');
      const name = section.name + ' — ' + s.label;
      stage.setAttribute('aria-label', name + ': drag to wipe between the good case and the failure case');

      stage.appendChild(layer('cs-layer-good', s.good, name + ' — good case'));
      stage.appendChild(layer('cs-layer-bad', s.bad, name + ' — failure case'));
      stage.appendChild(badge('cs-badge-good', 'Good Case'));
      stage.appendChild(badge('cs-badge-bad', 'Failure Case'));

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

    // The scene picker for this section only.
    function renderThumbs() {
      thumbs.innerHTML = '';
      section.scenes.forEach(function (s, index) {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'cs-thumb' + (index === state.index ? ' is-active' : '');
        btn.setAttribute('aria-pressed', index === state.index ? 'true' : 'false');
        btn.innerHTML =
          '<img src="' + s.thumb + '" alt="' + section.name + ' ' + s.label + '" loading="lazy" ' +
               'onerror="this.style.visibility=\'hidden\'">' +
          '<div class="cs-thumb-name">' + s.label + '</div>';
        btn.onclick = function () { select(index); };
        thumbs.appendChild(btn);
      });
    }

    function select(i) {
      if (i === state.index) return;
      state.index = i;
      // Recenter: carrying a wipe parked at 0/100% into a new scene would hide one of its two clips.
      state.split = 50;
      renderStage();
      renderThumbs();
    }

    renderStage();
    renderThumbs();
    bindDrag();

    // Don't burn cycles decoding video that is scrolled off-screen -- with one
    // player per failure mode there are now several pairs on the page.
    if ('IntersectionObserver' in window) {
      new IntersectionObserver(function (entries) {
        entries.forEach(function (e) {
          if (state.paused) return;
          if (e.isIntersecting) playAll(); else pauseAll();
        });
      }, { threshold: 0.15 }).observe(stage);
    }
  }

  document.addEventListener('DOMContentLoaded', function () {
    const mount = document.getElementById('cs-sections');
    if (!mount) return;
    SECTIONS.forEach(function (section) {
      if (section.scenes && section.scenes.length) makeViewer(section, mount);
    });
  });
})();
