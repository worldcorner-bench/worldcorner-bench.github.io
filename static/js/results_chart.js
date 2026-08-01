// WorldCorner interactive results explorer.
// Renders horizontal grouped bar charts from WORLDCORNER_DATA (results_data.js)
// with dimension / metric / split switching. Plain JS + SVG, no dependencies.

(function () {
  'use strict';

  // ---- palette (validated: see static/data/build_results_data.py notes) ----
  const SERIES_COLORS = ['#2a78d6', '#eb6834'];      // slot 1 blue, slot 2 orange
  const REF_COLOR = '#3f3e3b';                       // normal-scene reference marker
  const INK = '#0b0b0b';
  const INK2 = '#52514e';
  const MUTED = '#898781';
  const GRID = '#e1e0d9';
  const BASELINE = '#c3c2b7';
  const GOOD = '#006300';
  const BAD = '#d03b3b';

  const state = { dim: 'G', metric: 'g1', split: 'Overall', table: false };
  let D = null;

  function el(tag, attrs, parent) {
    const node = document.createElementNS('http://www.w3.org/2000/svg', tag);
    for (const k in attrs) node.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(node);
    return node;
  }

  function fmt(v) {
    if (v === null || v === undefined || Number.isNaN(v)) return '–';
    const a = Math.abs(v);
    if (a >= 100) return v.toFixed(0);
    if (a >= 10) return v.toFixed(1);
    if (a >= 1) return v.toFixed(2);
    return v.toFixed(3);
  }

  function niceTicks(max, count) {
    const raw = max / count;
    const mag = Math.pow(10, Math.floor(Math.log10(raw)));
    const norm = raw / mag;
    const step = (norm <= 1 ? 1 : norm <= 2 ? 2 : norm <= 2.5 ? 2.5 : norm <= 5 ? 5 : 10) * mag;
    const ticks = [];
    for (let t = 0; t <= max + 1e-9; t += step) ticks.push(+t.toFixed(10));
    return ticks;
  }

  function metricOf(key) { return D.metrics[key]; }
  function dimOf(key) { return D.dimensions.find(d => d.key === key); }

  // Combined views: one pill / card rendering several sub-metric charts stacked.
  const COMBINED = {
    c3: {
      code: 'C3', name: '3D Object Alignment',
      desc: 'Whether controlled traffic participants are realized as recognizable 3D objects aligned with the specified conditions: C3.1 treats the 3D control boxes as ground truth and reports detection mAP, while C3.2 measures how closely realized objects follow the specified geometry, motion, and attributes.',
      parts: ['c3_1', 'c3_2']
    }
  };
  const PART_TO_COMBINED = {};
  Object.keys(COMBINED).forEach(k => COMBINED[k].parts.forEach(p => { PART_TO_COMBINED[p] = k; }));

  function viewOf(key) { return COMBINED[key] || D.metrics[key]; }
  function partsOf(key) { return COMBINED[key] ? COMBINED[key].parts : [key]; }
  function pillKeysFor(dim) {
    const keys = [];
    dim.metrics.forEach(k => {
      const key = PART_TO_COMBINED[k] || k;
      if (!keys.includes(key)) keys.push(key);
    });
    return keys;
  }

  // ---------------- controls ----------------

  function buildTabs() {
    const host = document.getElementById('re-tabs');
    host.innerHTML = '';
    D.dimensions.forEach(dim => {
      const b = document.createElement('button');
      b.className = 're-tab' + (dim.key === state.dim ? ' is-active' : '');
      b.style.setProperty('--dim-color', dim.color);
      b.textContent = dim.name;
      b.onclick = () => {
        state.dim = dim.key;
        const pills = pillKeysFor(dimOf(dim.key));
        if (!pills.includes(state.metric)) state.metric = pills[0];
        renderAll();
      };
      host.appendChild(b);
    });
  }

  function buildMetricPills() {
    const host = document.getElementById('re-metrics');
    host.innerHTML = '';
    pillKeysFor(dimOf(state.dim)).forEach(key => {
      const m = viewOf(key);
      const b = document.createElement('button');
      b.className = 're-pill' + (key === state.metric ? ' is-active' : '');
      b.innerHTML = '<b>' + m.code + '</b>&nbsp;' + m.name;
      b.onclick = () => { state.metric = key; renderAll(); };
      host.appendChild(b);
    });
  }

  function buildSplitControl() {
    const host = document.getElementById('re-splits');
    host.innerHTML = '';
    const labels = { 'Overall': 'Overall', 'Other as attacker': 'Other as Attacker', 'Ego as attacker': 'Ego as Attacker' };
    D.splits.forEach(split => {
      const b = document.createElement('button');
      b.className = 're-seg' + (split === state.split ? ' is-active' : '');
      b.textContent = labels[split] || split;
      b.onclick = () => { state.split = split; renderAll(); };
      host.appendChild(b);
    });
  }

  // ---------------- chart ----------------

  function barPath(x0, y, w, h, r) {
    // square at the baseline (left), rounded data-end (right)
    if (w <= 0) return '';
    const rr = Math.min(r, w, h / 2);
    return 'M' + x0 + ' ' + y +
      'H' + (x0 + w - rr) +
      'a' + rr + ' ' + rr + ' 0 0 1 ' + rr + ' ' + rr +
      'V' + (y + h - rr) +
      'a' + rr + ' ' + rr + ' 0 0 1 -' + rr + ' ' + rr +
      'H' + x0 + 'Z';
  }

  function renderChart() {
    const host = document.getElementById('re-chart');
    host.innerHTML = '';
    const parts = partsOf(state.metric);
    parts.forEach(pk => {
      const pm = metricOf(pk);
      if (parts.length > 1) {
        const h = document.createElement('div');
        h.className = 're-sub-title';
        h.innerHTML = '<b>' + pm.code + '</b>&nbsp; ' + pm.name;
        host.appendChild(h);
      }
      renderOneChart(pm, host);
    });
    renderLegend(metricOf(parts[0]));
  }

  function renderOneChart(m, container) {
    const host = document.getElementById('re-chart');
    const tooltip = document.getElementById('re-tooltip');

    const nSeries = m.series.length;
    const seriesVals = m.series.map(s => s.values[state.split]);
    const ref = m.reference;

    // geometry
    const W = 880, mL = 128, mR = 74, mT = 10, mB = 40;
    const barH = nSeries === 1 ? 16 : 13, barGap = 2, groupPad = nSeries === 1 ? 16 : 15;
    const groupH = nSeries * barH + (nSeries - 1) * barGap + groupPad;
    const plotW = W - mL - mR;
    const plotH = D.models.length * groupH;
    const H = plotH + mT + mB;

    // shared axis across ALL splits so Overall / Other / Ego charts are directly comparable
    const allVals = [];
    m.series.forEach(s => {
      D.splits.forEach(sp => {
        (s.values[sp] || []).forEach(v => { if (v != null) allVals.push(v); });
      });
    });
    if (ref) ref.forEach(v => { if (v != null) allVals.push(v); });
    const dataMax = Math.max.apply(null, allVals);
    const axisMax = m.axisMax || dataMax * 1.14;
    const x = v => mL + (v / axisMax) * plotW;

    const svg = el('svg', {
      viewBox: '0 0 ' + W + ' ' + H,
      role: 'img',
      'aria-label': m.code + ' ' + m.name + ' — ' + state.split
    });
    svg.style.width = '100%';
    svg.style.height = 'auto';
    svg.style.display = 'block';

    // gridlines + ticks
    const ticks = niceTicks(axisMax, 5);
    ticks.forEach(t => {
      el('line', { x1: x(t), y1: mT, x2: x(t), y2: mT + plotH, stroke: t === 0 ? BASELINE : GRID, 'stroke-width': 1 }, svg);
      const lbl = el('text', { x: x(t), y: mT + plotH + 16, 'text-anchor': 'middle', fill: MUTED, 'font-size': 11 }, svg);
      lbl.textContent = String(+t.toFixed(4));
    });

    // axis caption
    const cap = el('text', {
      x: mL + plotW / 2, y: H - 6, 'text-anchor': 'middle',
      fill: INK2, 'font-size': 12, 'font-weight': 600
    }, svg);
    cap.textContent = m.unit + (m.higherBetter ? '  ·  higher is better ↑' : '  ·  lower is better ↓');

    // rows
    D.models.forEach((model, i) => {
      const gy = mT + i * groupH;
      const innerTop = gy + groupPad / 2;

      const name = el('text', {
        x: mL - 10, y: gy + groupH / 2 + 4, 'text-anchor': 'end',
        fill: INK2, 'font-size': 12.5, 'font-weight': 600
      }, svg);
      name.textContent = model;

      const labelSpecs = [];
      const refX = ref && ref[i] != null ? x(ref[i]) : null;

      m.series.forEach((s, si) => {
        const v = s.values[state.split][i];
        const by = innerTop + si * (barH + barGap);
        if (v == null) {
          labelSpecs.push({ x: mL + 6, y: by + barH - 3, text: '–' });
          return;
        }
        const w = Math.max((v / axisMax) * plotW, 0.75);
        const bar = el('path', { d: barPath(mL, by, w, barH, 4), fill: SERIES_COLORS[si] }, svg);

        // value label at the tip; dodge the reference marker when it sits on it
        const text = fmt(v);
        let lx = mL + w + 6;
        if (refX !== null && refX > mL + w - 4 && refX < lx + text.length * 6.6) {
          lx = refX + 9;
        }
        labelSpecs.push({ x: lx, y: by + barH - 3, text: text });

        // hover target slightly bigger than the mark
        const hit = el('rect', {
          x: mL, y: by - 2, width: Math.max(w + 12, 24), height: barH + 4,
          fill: 'transparent', cursor: 'default'
        }, svg);
        hit.addEventListener('mousemove', ev => {
          let html = '<b>' + model + '</b><br>' + s.label + ': <b>' + fmt(v) + '</b> ' +
            '<span class="re-tt-unit">' + m.unit + '</span>';
          if (ref && si === 0 && ref[i] != null) {
            const delta = v - ref[i];
            const improved = m.higherBetter ? delta >= 0 : delta <= 0;
            html += '<br>Normal scenes: ' + fmt(ref[i]) +
              ' <span style="color:' + (improved ? GOOD : BAD) + '">(' +
              (delta >= 0 ? '+' : '−') + fmt(Math.abs(delta)) + ')</span>';
          }
          tooltip.innerHTML = html;
          tooltip.style.opacity = 1;
          const box = host.getBoundingClientRect();
          let tx = ev.clientX - box.left + 14, ty = ev.clientY - box.top - 10;
          tooltip.style.left = Math.min(tx, box.width - tooltip.offsetWidth - 4) + 'px';
          tooltip.style.top = ty + 'px';
        });
        hit.addEventListener('mouseleave', () => { tooltip.style.opacity = 0; });
        hit.addEventListener('mouseenter', () => { bar.setAttribute('fill-opacity', '0.85'); });
        hit.addEventListener('mouseout', () => { bar.setAttribute('fill-opacity', '1'); });
      });

      // normal-scene reference marker (I-bar), then labels on top
      if (refX !== null) {
        const y1 = innerTop - 1;
        const y2 = innerTop + nSeries * barH + (nSeries - 1) * barGap + 1;
        el('line', { x1: refX, y1: y1, x2: refX, y2: y2, stroke: REF_COLOR, 'stroke-width': 2 }, svg);
        el('line', { x1: refX - 4, y1: y1, x2: refX + 4, y2: y1, stroke: REF_COLOR, 'stroke-width': 2 }, svg);
        el('line', { x1: refX - 4, y1: y2, x2: refX + 4, y2: y2, stroke: REF_COLOR, 'stroke-width': 2 }, svg);
      }
      labelSpecs.forEach(spec => {
        const label = el('text', {
          x: spec.x, y: spec.y,
          fill: MUTED, 'font-size': 11, 'font-variant-numeric': 'tabular-nums'
        }, svg);
        label.textContent = spec.text;
      });
    });

    container.appendChild(svg);
  }

  function renderLegend(m) {
    const legend = document.getElementById('re-legend');
    legend.innerHTML = '';
    if (m.series.length > 1) {
      m.series.forEach((s, si) => {
        legend.insertAdjacentHTML('beforeend',
          '<span class="re-key"><span class="re-swatch" style="background:' + SERIES_COLORS[si] + '"></span>' +
          'Corner cases · ' + s.label + '</span>');
      });
    } else {
      legend.insertAdjacentHTML('beforeend',
        '<span class="re-key"><span class="re-swatch" style="background:' + SERIES_COLORS[0] + '"></span>' +
        m.series[0].label + '</span>');
    }
    if (m.reference) {
      legend.insertAdjacentHTML('beforeend',
        '<span class="re-key"><span class="re-ibar"></span>Normal driving scenes (reference)</span>');
    }
  }

  // ---------------- table view ----------------

  function renderTable() {
    const host = document.getElementById('re-table');
    const parts = partsOf(state.metric);
    let html = '';
    parts.forEach(pk => {
      const m = metricOf(pk);
      const ref = m.reference;
      if (parts.length > 1) {
        html += '<div class="re-sub-title"><b>' + m.code + '</b>&nbsp; ' + m.name + '</div>';
      }
      html += '<table class="table is-striped is-fullwidth is-narrow"><thead><tr><th>Model</th>';
      m.series.forEach(s => { html += '<th class="has-text-right">' + s.label + '</th>'; });
      if (ref) html += '<th class="has-text-right">Normal scenes</th>';
      html += '</tr></thead><tbody>';
      D.models.forEach((model, i) => {
        html += '<tr><td>' + model + '</td>';
        m.series.forEach(s => {
          html += '<td class="has-text-right">' + fmt(s.values[state.split][i]) + '</td>';
        });
        if (ref) html += '<td class="has-text-right">' + fmt(ref[i]) + '</td>';
        html += '</tr>';
      });
      html += '</tbody></table>';
    });
    host.innerHTML = html;
  }

  // ---------------- qualitative examples ----------------
  // Per-metric representative cases; c3_1/c3_2 share the 3D-alignment pair.
  const IMG = 'static/images/';
  const EXAMPLES = {
    g1: { items: [
      { img: IMG + 'case_g1_good.png', good: true,  label: 'The key vehicle is rendered completely and sharply' },
      { img: IMG + 'case_g1_bad.png',  good: false, label: 'The key vehicle is rendered with low quality' } ] },
    g2: { items: [
      { img: IMG + 'case_g2_good.png', good: true,  label: 'The same identifiable vehicle persists across key moments' },
      { img: IMG + 'case_g2_bad.png',  good: false, label: 'The vehicle identity switches across frames' } ] },
    g3: { items: [
      { img: IMG + 'case_g3_good.png', good: true,  label: 'Low depth discrepancy: stable depth structure across the key frames' },
      { img: IMG + 'case_g3_bad.png',  good: false, label: 'High depth discrepancy: scene geometry drifts across the key frames' } ],
      note: 'Estimated depth maps of one camera view at three key frames.' },
    g4: { items: [
      { img: IMG + 'case_g4_good.png', good: true,  label: 'High semantic consistency: stable segmentation across the key frames' },
      { img: IMG + 'case_g4_bad.png',  good: false, label: 'Low semantic consistency: semantic structures flicker and mutate' } ],
      note: 'Segmentation masks of one camera view at three key frames.' },
    c1: { items: [
      { img: IMG + 'case_c1_good.png', good: true,  label: 'Predicted BEV map matches the conditioned road layout' },
      { img: IMG + 'case_c1_bad.png',  good: false, label: 'Predicted BEV map deviates from the conditioned layout' } ],
      note: 'Each example &mdash; top: map condition &middot; bottom: BEV map predicted from the generated video.' },
    c2: { items: [
      { img: IMG + 'case_2d_good.png', good: true,  label: 'Controlled vehicle realized at the specified 2D location' },
      { img: IMG + 'case_2d_bad.png',  good: false, label: '2D alignment failure: the vehicle drifts from the specified location' } ] },
    c3: { items: [
      { img: IMG + 'case_3d_good.png', good: true,  label: '3D detections from the generated video match the control boxes' },
      { img: IMG + 'case_3d_bad.png',  good: false, label: '3D alignment failure: the realized object deviates from the specified geometry' } ] },
    c4: { items: [
      { img: IMG + 'case_c4_good.png', good: true,  label: 'No spurious vehicles beyond the control condition' },
      { img: IMG + 'case_c4_bad.png',  good: false, label: 'Hallucinated vehicles appear in the generated scene' } ] },
    e1: { items: [
      { img: IMG + 'case_e1_good.png', good: true,  label: 'Event progression realized: the critical vehicle persists' },
      { img: IMG + 'case_e1_bad.png',  good: false, label: 'Critical vehicle lost during the event' } ] },
    e2: { items: [
      { img: IMG + 'case_e2_good.png', good: true,  label: 'Reproduced contact type matches the specified event' },
      { img: IMG + 'case_e2_bad.png',  good: false, label: 'The generated video realizes a different contact type' } ] },
    e3: { items: [
      { img: IMG + 'case_e3_good.png', good: true,  label: 'Event severity follows the specified condition' },
      { img: IMG + 'case_e3_bad.png',  good: false, label: 'Severity deviates markedly from the specified interaction' } ] },
    u1: { items: [
      { img: IMG + 'ads_case_good.png', good: true,  label: 'The adversarial vehicle is recognized and avoided' },
      { img: IMG + 'ads_case_bad.png',  good: false, label: 'The adversarial vehicle is not recognized' } ],
      note: 'Blue: ego vehicle &middot; Purple: adversarial vehicle &middot; Green: original trajectory &middot; Red: ADS-planned trajectory.' }
  };

  function renderExamples() {
    const box = document.getElementById('re-examples');
    if (!box) return;
    const ex = EXAMPLES[state.metric];
    if (!ex) { box.style.display = 'none'; return; }
    box.style.display = '';
    const m = viewOf(state.metric);
    document.getElementById('re-examples-title').textContent =
      'Qualitative examples — ' + (ex.title || (m.code + ' ' + m.name));
    let html = '';
    ex.items.forEach(it => {
      html += '<div class="re-case-row">' +
        '<img src="' + it.img + '" alt="' + it.label + '" loading="lazy">' +
        '<div class="case-label ' + (it.good ? 'good-label' : 'bad-label') + '">' +
        '<i class="fas ' + (it.good ? 'fa-check-circle' : 'fa-times-circle') + '"></i> ' +
        it.label + '</div></div>';
    });
    if (ex.note) {
      html += '<p class="figure-caption has-text-centered" style="margin: 0.6rem auto 0;">' + ex.note + '</p>';
    }
    document.getElementById('re-examples-body').innerHTML = html;
  }

  // ---------------- glue ----------------

  function renderAll() {
    const m = viewOf(state.metric);
    const dim = dimOf(state.dim);

    buildTabs();
    buildMetricPills();
    buildSplitControl();

    document.getElementById('re-title').innerHTML =
      '<span class="re-code" style="background:' + dim.color + '">' + m.code + '</span> ' + m.name;
    document.getElementById('re-desc').textContent = m.desc;

    renderChart();
    renderTable();
    document.getElementById('re-chart').style.display = state.table ? 'none' : 'block';
    document.getElementById('re-legend').style.display = state.table ? 'none' : 'flex';
    document.getElementById('re-table').style.display = state.table ? 'block' : 'none';
    const tbtn = document.getElementById('re-table-btn');
    tbtn.innerHTML = state.table
      ? '<i class="fas fa-chart-bar"></i>&nbsp; Chart'
      : '<i class="fas fa-table"></i>&nbsp; Data table';

    // qualitative examples follow the selected metric
    renderExamples();
  }

  document.addEventListener('DOMContentLoaded', function () {
    if (typeof WORLDCORNER_DATA === 'undefined') return;
    D = WORLDCORNER_DATA;
    // deep link: #m:<metric key>, e.g. index.html#m:c3 (part keys like c3_1 map to their combined view)
    const h = (location.hash || '').match(/m:([a-z0-9_]+)/);
    if (h) {
      const key = PART_TO_COMBINED[h[1]] || h[1];
      if (viewOf(key)) {
        state.metric = key;
        state.dim = D.dimensions.find(d => d.metrics.includes(partsOf(key)[0])).key;
      }
    }
    const tbtn = document.getElementById('re-table-btn');
    tbtn.onclick = () => { state.table = !state.table; renderAll(); };
    renderAll();
  });
})();
