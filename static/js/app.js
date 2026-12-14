/* Asosiy markaz — umumiy skript (Bootstrap 4 + jQuery) */
$(function () {
  // Tasdiqlash modali (o'chirish/arxivlash): tugmadagi data-action (POST manzil), data-title,
  // data-text, data-confirm (tugma matni) va data-btn (tugma sinfi) qo'yiladi.
  var defaults = {
    title: $('#confirmDeleteTitle').text(),
    text: $('#confirmDeleteText').text(),
    confirm: $('#confirmDeleteSubmit').text(),
    btn: 'btn-danger'
  };
  $('#confirmDeleteModal').on('show.bs.modal', function (event) {
    var trigger = $(event.relatedTarget);
    $('#confirmDeleteForm').attr('action', trigger.data('action') || '');
    $('#confirmDeleteTitle').text(trigger.data('title') || defaults.title);
    $('#confirmDeleteText').text(trigger.data('text') || defaults.text);
    $('#confirmDeleteSubmit')
      .text(trigger.data('confirm') || defaults.confirm)
      .removeClass('btn-danger btn-warning btn-primary')
      .addClass(trigger.data('btn') || defaults.btn);
  });

  // To'lovni bekor qilish modali (billing/tolov_royxati.html): tugmadagi data-action (POST manzil)
  // va data-text modal ichiga qo'yiladi, sabab maydoni tozalanadi.
  $('#bekorModal').on('show.bs.modal', function (event) {
    var trigger = $(event.relatedTarget);
    $('#bekorForm').attr('action', trigger.data('action') || '');
    $('#bekorModalText').text(trigger.data('text') || '');
    $('#bekorSabab').val('');
  });

  // Inline onclick o'rniga: <button data-ui="print|back"> (data-action — POST manzil uchun band)
  $(document).on('click', '[data-ui="print"]', function () {
    window.print();
  });
  $(document).on('click', '[data-ui="back"]', function () {
    window.history.back();
  });

  // Mobil sidebar: ochish/yopish (desktopda sidebar doim ko'rinadi)
  function setSidebar(open) {
    document.body.classList.toggle('sidebar-open', open);
    document.querySelectorAll('[data-sidebar-toggle]').forEach(function (btn) {
      btn.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
  }
  $(document).on('click', '[data-sidebar-toggle]', function () {
    setSidebar(!document.body.classList.contains('sidebar-open'));
  });
  $(document).on('click', '[data-sidebar-close]', function () {
    setSidebar(false);
  });
  $(document).on('keydown', function (event) {
    if (event.key === 'Escape') {
      setSidebar(false);
    }
  });
  $(window).on('resize', function () {
    if (window.innerWidth > 991) {
      setSidebar(false);
    }
  });

  // Toast xabarlar (Django messages): 20 s dan keyin o'zi yopiladi
  initToasts();

  // Real-time filtrlash: tugmasiz, yozish/tanlash zahoti serverdan natija yangilanadi
  initLiveFilters();
});

/* Toast xabarlar: slide-in (o'ngdan), 20 s avtoyopilish, X — darhol chiqish animatsiyasi.
   Har bir toast'ning o'z taymeri bor; chiqishdan keyin DOM'dan olib tashlanadi. */
function initToasts() {
  var AUTOCLOSE_MS = 20000;
  var LEAVE_FALLBACK_MS = 500;
  var stack = document.getElementById('toastStack');
  if (!stack) {
    return;
  }

  stack.querySelectorAll('[data-toast]').forEach(function (toast) {
    if (toast.dataset.toastBound) {
      return;
    }
    toast.dataset.toastBound = '1';
    var timer = null;
    var leaving = false;

    function dismiss() {
      if (leaving) {
        return;
      }
      leaving = true;
      window.clearTimeout(timer);
      toast.classList.remove('is-visible');
      toast.classList.add('is-leaving');
      var removed = false;
      function removeToast() {
        if (removed) {
          return;
        }
        removed = true;
        if (toast.parentNode) {
          toast.parentNode.removeChild(toast);
        }
      }
      toast.addEventListener('transitionend', removeToast, { once: true });
      window.setTimeout(removeToast, LEAVE_FALLBACK_MS);
    }

    var closeBtn = toast.querySelector('[data-toast-close]');
    if (closeBtn) {
      closeBtn.addEventListener('click', dismiss);
    }

    // Kirayotgan animatsiya uchun class keyingi kadrda qo'shiladi
    window.requestAnimationFrame(function () {
      window.requestAnimationFrame(function () {
        toast.classList.add('is-visible');
      });
    });
    timer = window.setTimeout(dismiss, AUTOCLOSE_MS);
  });
}

function initLiveFilters() {
  var forms = document.querySelectorAll('form[data-live-filter]');
  if (!forms.length || !window.fetch || !window.DOMParser) {
    return;
  }

  forms.forEach(function (form) {
    var results = document.querySelector('[data-live-results]');
    if (!results) {
      return;
    }

    var timer = null;
    var controller = null;
    var lastUrl = buildUrl(form);

    function buildUrl(targetForm) {
      var params = new URLSearchParams();
      var data = new FormData(targetForm);
      data.forEach(function (value, key) {
        var text = typeof value === 'string' ? value.trim() : value;
        if (text !== '') {
          params.append(key, typeof value === 'string' ? value : String(value));
        }
      });
      var query = params.toString();
      var action = targetForm.getAttribute('action') || window.location.pathname;
      return query ? action + '?' + query : action;
    }

    function applyUpdate(force) {
      var url = buildUrl(form);
      if (!force && url === lastUrl) {
        return;
      }
      lastUrl = url;

      if (controller) {
        controller.abort();
      }
      controller = window.AbortController ? new AbortController() : null;
      results.classList.add('is-loading');
      results.setAttribute('aria-busy', 'true');

      fetch(url, {
        signal: controller ? controller.signal : undefined,
        credentials: 'same-origin',
        headers: { 'X-Requested-With': 'XMLHttpRequest' }
      })
        .then(function (response) {
          if (!response.ok || (response.redirected && response.url.indexOf('/login') !== -1)) {
            window.location.assign(url);
            return null;
          }
          return response.text();
        })
        .then(function (html) {
          if (html === null) {
            return;
          }
          var doc = new DOMParser().parseFromString(html, 'text/html');
          var nextResults = doc.querySelector('[data-live-results]');
          if (!nextResults) {
            window.location.assign(url);
            return;
          }
          results.innerHTML = nextResults.innerHTML;
          doc.querySelectorAll('[data-live-slot]').forEach(function (freshSlot) {
            var name = freshSlot.getAttribute('data-live-slot');
            var currentSlot = document.querySelector('[data-live-slot="' + name + '"]');
            if (currentSlot) {
              currentSlot.replaceWith(document.importNode(freshSlot, true));
            }
          });
          if (window.history && window.history.replaceState) {
            window.history.replaceState({}, '', url);
          }
          document.dispatchEvent(new CustomEvent('livefilter:updated', { detail: { url: url } }));
        })
        .catch(function (err) {
          if (err && err.name === 'AbortError') {
            return;
          }
          window.location.assign(url);
        })
        .finally(function () {
          results.classList.remove('is-loading');
          results.removeAttribute('aria-busy');
        });
    }

    function scheduleUpdate(delay) {
      window.clearTimeout(timer);
      if (delay > 0) {
        timer = window.setTimeout(function () {
          applyUpdate(false);
        }, delay);
      } else {
        applyUpdate(false);
      }
    }

    form.addEventListener('submit', function (event) {
      event.preventDefault();
      window.clearTimeout(timer);
      applyUpdate(true);
    });

    form.addEventListener('input', function (event) {
      var target = event.target;
      if (target && (target.type === 'search' || target.type === 'text')) {
        scheduleUpdate(250);
      }
    });

    form.addEventListener('search', function () {
      scheduleUpdate(0);
    });

    form.addEventListener('change', function (event) {
      var target = event.target;
      if (target && target.type !== 'search' && target.type !== 'text') {
        scheduleUpdate(0);
      }
    });
  });
}
