/* ==========================================================================
   Planwright Frontend Interactions (Vanilla JS, 100% Offline)
   ========================================================================== */
(function () {
  'use strict';

  /* Toast Helper */
  function showToast(message, type) {
    var container = document.getElementById('pw-toast-container');
    if (!container) return;
    var el = document.createElement('div');
    el.className = 'toast' + (type ? ' toast--' + type : '');
    el.setAttribute('role', 'status');
    el.textContent = message;
    container.appendChild(el);
    setTimeout(function () {
      el.style.opacity = '0';
      el.style.transition = 'opacity 180ms ease';
      setTimeout(function () {
        if (el.parentNode) el.parentNode.removeChild(el);
      }, 200);
    }, 3200);
  }

  window.Planwright = {
    toast: showToast
  };

  /* Mobile Sidebar Drawer */
  var sidebar = document.getElementById('pw-sidebar');
  var backdrop = document.getElementById('pw-sidebar-backdrop');
  var menuBtn = document.getElementById('pw-mobile-menu-btn');

  function closeSidebar() {
    if (sidebar) sidebar.classList.remove('is-open');
    if (backdrop) backdrop.classList.remove('is-open');
  }
  function toggleSidebar() {
    if (!sidebar) return;
    var open = sidebar.classList.toggle('is-open');
    if (backdrop) backdrop.classList.toggle('is-open', open);
  }
  if (menuBtn) menuBtn.addEventListener('click', toggleSidebar);
  if (backdrop) backdrop.addEventListener('click', closeSidebar);

  /* Dropdowns ([data-dropdown-toggle]) */
  function closeAllDropdowns(except) {
    document.querySelectorAll('.dropdown.is-open').forEach(function (dd) {
      if (dd !== except) {
        dd.classList.remove('is-open');
        var btn = dd.querySelector('[data-dropdown-toggle]');
        if (btn) btn.setAttribute('aria-expanded', 'false');
      }
    });
  }

  document.addEventListener('click', function (e) {
    var toggle = e.target.closest('[data-dropdown-toggle]');
    if (toggle) {
      e.preventDefault();
      var dd = toggle.closest('.dropdown');
      if (!dd) return;
      var willOpen = !dd.classList.contains('is-open');
      closeAllDropdowns(dd);
      dd.classList.toggle('is-open', willOpen);
      toggle.setAttribute('aria-expanded', willOpen ? 'true' : 'false');
      return;
    }
    if (!e.target.closest('.dropdown')) {
      closeAllDropdowns(null);
    }
  });

  /* Modals ([data-modal-open], [data-modal-close]) */
  function openModal(id) {
    var modal = document.getElementById(id);
    if (!modal) return;
    modal.classList.add('is-open');
    modal.setAttribute('aria-hidden', 'false');
    var firstInput = modal.querySelector('input:not([type="hidden"]), select, textarea, button.btn-primary, button.btn-danger');
    if (firstInput) firstInput.focus();
  }

  function closeModal(modal) {
    if (!modal) return;
    modal.classList.remove('is-open');
    modal.setAttribute('aria-hidden', 'true');
  }

  document.addEventListener('click', function (e) {
    var openBtn = e.target.closest('[data-modal-open]');
    if (openBtn) {
      e.preventDefault();
      openModal(openBtn.getAttribute('data-modal-open'));
      return;
    }
    var closeBtn = e.target.closest('[data-modal-close]');
    if (closeBtn) {
      e.preventDefault();
      closeModal(closeBtn.closest('.modal-overlay'));
      return;
    }
    if (e.target.classList && e.target.classList.contains('modal-overlay')) {
      closeModal(e.target);
    }
  });

  /* Confirmation Modal ([data-confirm]) */
  var confirmModal = document.getElementById('pw-confirm-modal');
  var confirmTitle = document.getElementById('pw-confirm-title');
  var confirmMessage = document.getElementById('pw-confirm-message');
  var confirmSubmit = document.getElementById('pw-confirm-submit');
  var pendingForm = null;
  var pendingHref = null;

  document.addEventListener('click', function (e) {
    var trigger = e.target.closest('[data-confirm]');
    if (!trigger || !confirmModal) return;
    if (trigger.getAttribute('data-confirmed') === 'true') {
      trigger.removeAttribute('data-confirmed');
      return;
    }
    e.preventDefault();
    var msg = trigger.getAttribute('data-confirm') || 'Are you sure you want to continue?';
    var title = trigger.getAttribute('data-confirm-title') || 'Confirm action';
    var cta = trigger.getAttribute('data-confirm-cta') || 'Confirm';
    var isDanger = trigger.getAttribute('data-confirm-danger') !== 'false';

    if (confirmTitle) confirmTitle.textContent = title;
    if (confirmMessage) confirmMessage.textContent = msg;
    if (confirmSubmit) {
      confirmSubmit.textContent = cta;
      confirmSubmit.className = isDanger ? 'btn btn-danger' : 'btn btn-primary';
    }

    pendingForm = trigger.closest('form');
    pendingHref = trigger.tagName === 'A' ? trigger.getAttribute('href') : null;
    openModal('pw-confirm-modal');
  });

  if (confirmSubmit) {
    confirmSubmit.addEventListener('click', function () {
      closeModal(confirmModal);
      if (pendingForm) {
        var formToSubmit = pendingForm;
        pendingForm = null;
        formToSubmit.submit();
      } else if (pendingHref) {
        var url = pendingHref;
        pendingHref = null;
        window.location.href = url;
      }
    });
  }

  /* Flash Banner Dismiss */
  document.addEventListener('click', function (e) {
    var dismiss = e.target.closest('[data-dismiss-alert]');
    if (!dismiss) return;
    var alertEl = dismiss.closest('.alert');
    if (alertEl && alertEl.parentNode) {
      alertEl.parentNode.removeChild(alertEl);
    }
  });

  /* Copy to Clipboard ([data-copy-text] or [data-copy-target]) */
  document.addEventListener('click', function (e) {
    var btn = e.target.closest('[data-copy-text], [data-copy-target]');
    if (!btn) return;
    e.preventDefault();
    var text = btn.getAttribute('data-copy-text');
    if (!text) {
      var targetId = btn.getAttribute('data-copy-target');
      var targetEl = targetId ? document.getElementById(targetId) : null;
      text = targetEl ? (targetEl.value || targetEl.textContent || '').trim() : '';
    }
    if (!text) return;

    function onCopied() {
      showToast('Copied to clipboard', 'success');
    }

    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(onCopied, function () {
        fallbackCopy(text, onCopied);
      });
    } else {
      fallbackCopy(text, onCopied);
    }
  });

  function fallbackCopy(text, cb) {
    var ta = document.createElement('textarea');
    ta.value = text;
    ta.style.position = 'fixed';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    ta.select();
    try {
      document.execCommand('copy');
      if (cb) cb();
    } catch (err) {
      showToast('Unable to copy automatically', 'error');
    }
    document.body.removeChild(ta);
  }

  /* Keyboard Shortcuts: Escape closes overlays, '/' focuses global search */
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') {
      closeAllDropdowns(null);
      closeSidebar();
      document.querySelectorAll('.modal-overlay.is-open').forEach(closeModal);
      return;
    }
    if (e.key === '/' && !e.ctrlKey && !e.metaKey && !e.altKey) {
      var tag = (document.activeElement && document.activeElement.tagName || '').toLowerCase();
      if (tag === 'input' || tag === 'textarea' || tag === 'select') return;
      var searchInput = document.getElementById('pw-global-search');
      if (searchInput) {
        e.preventDefault();
        searchInput.focus();
      }
    }
  });

  /* Pricing Monthly/Annual Toggle */
  var billingButtons = document.querySelectorAll('[data-billing-cycle]');
  if (billingButtons.length) {
    billingButtons.forEach(function (btn) {
      btn.addEventListener('click', function () {
        var cycle = btn.getAttribute('data-billing-cycle');
        billingButtons.forEach(function (b) {
          b.classList.toggle('is-active', b === btn);
          b.setAttribute('aria-pressed', b === btn ? 'true' : 'false');
        });
        document.querySelectorAll('[data-price-monthly][data-price-annual]').forEach(function (el) {
          el.textContent = cycle === 'annual'
            ? el.getAttribute('data-price-annual')
            : el.getAttribute('data-price-monthly');
        });
        document.querySelectorAll('[data-billing-note]').forEach(function (el) {
          el.textContent = cycle === 'annual'
            ? 'Billed annually (save 20%)'
            : 'Billed monthly';
        });
      });
    });
  }

  /* Auto-Slug Preview on Signup */
  var slugSource = document.querySelector('[data-slug-source]');
  var slugTarget = document.querySelector('[data-slug-target]');
  if (slugSource && slugTarget) {
    slugSource.addEventListener('input', function () {
      var slug = slugSource.value
        .toLowerCase()
        .trim()
        .replace(/[^a-z0-9]+/g, '-')
        .replace(/^-+|-+$/g, '')
        .slice(0, 32);
      slugTarget.textContent = slug || 'your-org';
    });
  }

  /* SVG Chart Interactive Tooltips */
  document.querySelectorAll('[data-chart-wrap]').forEach(function (wrap) {
    var tip = wrap.querySelector('.chart-tooltip');
    if (!tip) return;
    wrap.querySelectorAll('[data-chart-tip]').forEach(function (bar) {
      bar.addEventListener('mouseenter', function () {
        tip.textContent = bar.getAttribute('data-chart-tip');
        var wrapRect = wrap.getBoundingClientRect();
        var barRect = bar.getBoundingClientRect();
        tip.style.left = (barRect.left - wrapRect.left + barRect.width / 2) + 'px';
        tip.style.top = (barRect.top - wrapRect.top - 8) + 'px';
        tip.classList.add('is-visible');
      });
      bar.addEventListener('mouseleave', function () {
        tip.classList.remove('is-visible');
      });
    });
  });

  /* Auto-open modal via ?modal=id */
  var params = new URLSearchParams(window.location.search);
  var modalParam = params.get('modal');
  if (modalParam) {
    openModal(modalParam);
  }
})();
