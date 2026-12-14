/* Hisobotlar diagrammalari. Chart.js (lokal) bo'lsa — u; bo'lmasa oddiy ustunlar.
   Matn DOM orqali (textContent) qo'yiladi — nomlarda HTML bo'lsa ham xavfsiz. */
(function () {
  var nf = new Intl.NumberFormat('ru-RU');
  var rootStyle = getComputedStyle(document.documentElement);

  function token(name, fallback) {
    var value = rootStyle.getPropertyValue(name);
    return (value && value.trim()) || fallback;
  }

  var colors = [
    token('--indigo', '#4356E0'),
    token('--green', '#16A34A'),
    token('--amber', '#D98A0B'),
    token('--red', '#E5484D'),
    '#0EA5E9', '#8B5CF6', '#14B8A6', '#F97316', '#64748B', '#EC4899'
  ];
  var muted = token('--muted', '#7A86A8');
  var grid = token('--border', '#E7ECF6');
  var indigo = token('--indigo', '#4356E0');
  var controller = null;

  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) { node.className = cls; }
    if (text !== undefined) { node.textContent = text; }
    return node;
  }

  function fallback(box, labels, values) {
    var max = Math.max.apply(null, values.concat([1]));
    if (!labels.length) { box.appendChild(el('div', 'text-muted py-3 text-center', "Ma'lumot yo'q")); return; }
    labels.forEach(function (label, i) {
      var row = el('div', 'fb-row');
      var bar = el('div', 'fb-bar');
      var fill = el('span');
      fill.style.width = Math.round(values[i] * 100 / max) + '%';
      bar.appendChild(fill);
      row.appendChild(el('div', 'fb-label', label));
      row.appendChild(bar);
      row.appendChild(el('div', 'fb-value', nf.format(values[i])));
      box.appendChild(row);
    });
  }

  function chart(box, labels, values, type) {
    var canvas = document.createElement('canvas');
    box.appendChild(canvas);
    var pie = type === 'doughnut';
    var bar = type === 'bar';
    new window.Chart(canvas, {
      type: type,
      data: {
        labels: labels,
        datasets: [{
          data: values,
          backgroundColor: pie ? labels.map(function (_, i) { return colors[i % colors.length]; }) : indigo,
          hoverBackgroundColor: pie ? labels.map(function (_, i) { return colors[i % colors.length]; }) : token('--indigo-dark', '#3546C2'),
          borderRadius: bar ? 8 : 0,
          maxBarThickness: 40,
          borderWidth: 0
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: pie ? '68%' : undefined,
        plugins: {
          legend: {
            display: pie,
            position: 'bottom',
            labels: { boxWidth: 10, usePointStyle: true, color: muted, padding: 14, font: { size: 11 } }
          },
          tooltip: {
            callbacks: {
              label: function (ctx) {
                var value = ctx.parsed && ctx.parsed.y !== undefined ? ctx.parsed.y : ctx.parsed;
                return ' ' + nf.format(value) + " so'm";
              }
            }
          }
        },
        scales: pie ? {} : {
          x: { grid: { display: false }, ticks: { color: muted, maxRotation: 0, autoSkip: true, font: { size: 11 } } },
          y: {
            beginAtZero: true,
            grid: { color: grid },
            border: { display: false },
            ticks: { color: muted, callback: function (v) { return nf.format(v); }, font: { size: 11 } }
          }
        }
      }
    });
  }

  function loadCharts() {
    var root = document.getElementById('reports-charts');
    if (!root) { return; }
    if (controller) { controller.abort(); }
    controller = window.AbortController ? new AbortController() : null;

    fetch(root.dataset.url, {
      signal: controller ? controller.signal : undefined,
      credentials: 'same-origin',
      headers: { Accept: 'application/json' }
    })
      .then(function (r) { if (!r.ok) { throw new Error(r.status); } return r.json(); })
      .then(function (data) {
        root.querySelectorAll('[data-chart]').forEach(function (box) {
          box.innerHTML = '';
          var part = data[box.dataset.chart] || { labels: [] };
          var values = part[box.dataset.key] || [];
          if (window.Chart && part.labels.length) {
            chart(box, part.labels, values, box.dataset.type);
          } else {
            fallback(box, part.labels, values);
          }
        });
      })
      .catch(function (err) {
        if (err && err.name === 'AbortError') { return; }
        var errBox = document.getElementById('reports-error');
        if (errBox) { errBox.classList.remove('d-none'); }
      });
  }

  loadCharts();
  document.addEventListener('livefilter:updated', loadCharts);
})();
