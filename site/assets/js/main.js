(function () {
  'use strict';

  var body = document.body;
  var toggle = document.querySelector('.nav-toggle');
  var mobileNav = document.querySelector('.mobile-nav');
  var closeBtn = document.querySelector('.mobile-nav__close');

  function openNav() {
    if (!mobileNav) return;
    mobileNav.classList.add('is-open');
    mobileNav.setAttribute('aria-hidden', 'false');
    if (toggle) toggle.setAttribute('aria-expanded', 'true');
    body.style.overflow = 'hidden';
    var firstLink = mobileNav.querySelector('a');
    if (firstLink) firstLink.focus();
  }

  function closeNav() {
    if (!mobileNav) return;
    mobileNav.classList.remove('is-open');
    mobileNav.setAttribute('aria-hidden', 'true');
    if (toggle) toggle.setAttribute('aria-expanded', 'false');
    body.style.overflow = '';
    if (toggle) toggle.focus();
  }

  if (toggle) toggle.addEventListener('click', openNav);
  if (closeBtn) closeBtn.addEventListener('click', closeNav);

  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && mobileNav && mobileNav.classList.contains('is-open')) {
      closeNav();
    }
  });

  if (mobileNav) {
    mobileNav.querySelectorAll('a').forEach(function (link) {
      link.addEventListener('click', closeNav);
    });

    // Collapse each menu group on phones: the heading stays a link, and a chevron shows its pages.
    // The links stay in the HTML, so search engines still see every page.
    var rows = Array.prototype.slice.call(mobileNav.querySelectorAll('.mobile-nav__body > ul > li'));
    rows.forEach(function (row, i) {
      var isLocations = row.classList.contains('mobile-nav__locations');
      if (row.classList.contains('mobile-nav__sub')) return;
      var subs = [];
      for (var j = i + 1; j < rows.length; j++) {
        var next = rows[j];
        if (isLocations ? next.classList.contains('mobile-nav__locations') : !next.classList.contains('mobile-nav__sub')) break;
        subs.push(next);
      }
      if (!subs.length) return;
      var label = row.textContent.trim();
      var open = subs.some(function (s) { return s.querySelector('[aria-current="page"]'); });
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'mobile-nav__expand';
      btn.setAttribute('aria-expanded', open ? 'true' : 'false');
      btn.setAttribute('aria-label', 'Show ' + label + ' pages');
      btn.innerHTML = '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="6 9 12 15 18 9"/></svg>';
      row.classList.add('mobile-nav__group');
      row.appendChild(btn);
      subs.forEach(function (s) { s.hidden = !open; });
      function flip() {
        var now = btn.getAttribute('aria-expanded') !== 'true';
        btn.setAttribute('aria-expanded', now ? 'true' : 'false');
        subs.forEach(function (s) { s.hidden = !now; });
      }
      btn.addEventListener('click', flip);
      if (isLocations) {
        subs.forEach(function (s) { s.classList.add('mobile-nav__sub'); });
        row.addEventListener('click', function (e) { if (e.target !== btn && !btn.contains(e.target)) flip(); });
      }
    });
  }

  document.querySelectorAll('.accordion').forEach(function (accordion) {
    var items = accordion.querySelectorAll('.accordion__item');
    items.forEach(function (item, idx) {
      var btn = item.querySelector('.accordion__btn');
      var panel = item.querySelector('.accordion__panel');
      if (!btn || !panel) return;

      var initiallyOpen = idx === 0 && !accordion.hasAttribute('data-start-closed');
      item.setAttribute('aria-expanded', initiallyOpen ? 'true' : 'false');
      btn.setAttribute('aria-expanded', initiallyOpen ? 'true' : 'false');

      btn.addEventListener('click', function () {
        var isOpen = item.getAttribute('aria-expanded') === 'true';
        var nextState = isOpen ? 'false' : 'true';
        item.setAttribute('aria-expanded', nextState);
        btn.setAttribute('aria-expanded', nextState);
      });
    });
  });

  document.documentElement.classList.add('js');

  var header = document.querySelector('.site-header');
  if (header) {
    var onScroll = function () { header.classList.toggle('is-scrolled', window.scrollY > 8); };
    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });
  }

  document.querySelectorAll('.primary-nav .has-dropdown').forEach(function (item) {
    var btn = item.querySelector('.dropdown-toggle');
    if (!btn) return;
    var setOpen = function (open) {
      item.classList.toggle('is-open', open);
      btn.setAttribute('aria-expanded', open ? 'true' : 'false');
    };
    btn.addEventListener('click', function (e) {
      e.stopPropagation();
      setOpen(!item.classList.contains('is-open'));
    });
    document.addEventListener('click', function (e) {
      if (!item.contains(e.target)) setOpen(false);
    });
    item.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') { setOpen(false); btn.focus(); }
    });
  });

  var revealTargets = document.querySelectorAll(
    '.section-head, .feature, .cards > *, .loc, .pillar, .panel, .detail, .cta-band__panel'
  );
  if ('IntersectionObserver' in window && revealTargets.length) {
    var observer = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        entry.target.classList.add('is-visible');
        observer.unobserve(entry.target);
      });
    }, { rootMargin: '0px 0px -8% 0px', threshold: 0.08 });

    revealTargets.forEach(function (el) {
      if (el.getBoundingClientRect().top < window.innerHeight * 0.9) return;
      var siblings = Array.prototype.indexOf.call(el.parentElement.children, el);
      el.style.setProperty('--reveal-delay', Math.min(siblings, 4) * 70 + 'ms');
      el.classList.add('reveal');
      observer.observe(el);
    });
  }

  // Phones and tablets: keep one Get in Contact button in reach until the form is on screen.
  var enquiry = document.getElementById('enquiry');
  if (enquiry) {
    var bar = document.createElement('div');
    bar.className = 'mobile-cta';
    bar.innerHTML = '<a class="btn btn--primary" href="#enquiry">Get in Contact</a>';
    document.body.appendChild(bar);
    var link = bar.querySelector('a');
    var toggleBar = function () {
      var show = window.scrollY > 320 && enquiry.getBoundingClientRect().top > window.innerHeight * 0.85;
      bar.classList.toggle('is-visible', show);
      link.tabIndex = show ? 0 : -1;
    };
    toggleBar();
    window.addEventListener('scroll', toggleBar, { passive: true });
    window.addEventListener('resize', toggleBar);
  }

  var params = new URLSearchParams(window.location.search);
  if (params.get('sent') === 'true') {
    var success = document.querySelector('.form-success');
    var form = document.querySelector('form[name="contact"]');
    if (success) {
      success.classList.add('is-visible');
      success.setAttribute('tabindex', '-1');
      success.focus();
    }
    if (form) form.style.display = 'none';
  }
})();
