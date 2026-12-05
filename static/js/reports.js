/* Hisobotlar diagrammalari. Chart.js (lokal) bo'lsa — u; bo'lmasa oddiy ustunlar.
   Matn DOM orqali (textContent) qo'yiladi — nomlarda HTML bo'lsa ham xavfsiz. */
(function () {
  var root = document.getElementById('reports-charts');
  if (!root) { return; }
  var nf = new Intl.NumberFormat('ru-RU');
  var colors = ['#007bff', '#28a745', '#ffc107', '#dc3545', '#17a2b8', '#6f42c1', '#fd7e14', '#20c997', '#6c757d', '#e83e8c'];

  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) { node.className = cls; }
    if (text !== undefined) { node.textContent = text; }
    return node;
  }

  function fallback(box, labels, values) {
    var max = Math.max.apply(null, values.concat([1]));
    if (!labels.length) { box.appendChild(el('div', 'text-muted', "Ma'lumot yo'q")); return; }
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
    new window.Chart(canvas, {
      type: type,
      data: {
        labels: labels,
        datasets: [{
          data: values,
          backgroundColor: pie ? labels.map(function (_, i) { return colors[i % colors.length]; }) : '#007bff'
        }]
      },
      options: {
        responsive: true,
        plugins: { legend: { display: pie } },
        scales: pie ? {} : { y: { beginAtZero: true, ticks: { callback: function (v) { return nf.format(v); } } } }
      }
    });
  }

  fetch(root.dataset.url, { credentials: 'same-origin', headers: { Accept: 'application/json' } })
    .then(function (r) { if (!r.ok) { throw new Error(r.status); } return r.json(); })
    .then(function (data) {
      root.querySelectorAll('[data-chart]').forEach(function (box) {
        var part = data[box.dataset.chart] || { labels: [] };
        var values = part[box.dataset.key] || [];
        if (window.Chart && part.labels.length) {
          chart(box, part.labels, values, box.dataset.type);
        } else {
          fallback(box, part.labels, values);
        }
      });
    })
    .catch(function () {
      var err = document.getElementById('reports-error');
      if (err) { err.classList.remove('d-none'); }
    });
})();
