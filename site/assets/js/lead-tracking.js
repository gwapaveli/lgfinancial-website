// Lead capture for the main site (the /corporate-tax-planning/ ads page has its own copy).
// - Remembers where this visit came from and adds it to every form, so each lead email shows its source.
// - Sends page forms in the background and shows the thank-you message in place.
// - Reports leads to GA4 and Google Ads. gtag only loads on lgfinancial.ca, so nothing is sent elsewhere.
(function () {
  var FORM_CONVERSION = 'AW-17987592872/3q63CPuosfIcEKjFk4FD';  // "Website Contact Form Submit"
  var CALL_CONVERSION = 'AW-17987592872/hjFQCOiapKUdEKjFk4FD';  // same call action as the ads page
  // Both GA4 properties: the old one (owner unknown) and LG Financial Group's own, created 2026-11-07.
  var GA4 = ['G-1818C7CTPF', 'G-PZB9Z3019J'];

  var AI_SOURCES = /(^|\.)(chatgpt\.com|openai\.com|perplexity\.ai|claude\.ai|gemini\.google\.com|copilot\.microsoft\.com|meta\.ai)$/;
  var SEARCH_ENGINES = /(^|\.)(google\.[a-z.]+|bing\.com|duckduckgo\.com|yahoo\.[a-z.]+|ecosia\.org|search\.brave\.com)$/;

  function track(sendTo) {
    if (typeof gtag === 'function') gtag('event', 'conversion', { send_to: sendTo });
  }
  function event(name, params) {
    if (typeof gtag !== 'function') return;
    params.send_to = GA4;
    gtag('event', name, params);
  }
  function countLead(formName) {
    event('generate_lead', { form_name: formName });
    track(FORM_CONVERSION);
  }
  window.lgCountLead = countLead;  // the check-up page sends its own form and counts it with this

  function describeSource(params, referrerHost) {
    var utm = (params.get('utm_source') || '').toLowerCase();
    if (params.get('gclid')) return 'google ads';
    if (AI_SOURCES.test(utm)) return 'ai: ' + utm;
    if (AI_SOURCES.test(referrerHost)) return 'ai: ' + referrerHost;
    if (utm) return 'campaign: ' + utm;
    if (SEARCH_ENGINES.test(referrerHost)) return 'organic: ' + referrerHost;
    return referrerHost ? 'referral: ' + referrerHost : 'direct';
  }

  // First page of the visit decides the source; later pages in the session keep it.
  function visitDetails() {
    var saved = null;
    try { saved = JSON.parse(sessionStorage.getItem('lg_visit')); } catch (e) {}
    if (saved) return saved;

    var params = new URLSearchParams(location.search);
    var referrerHost = '';
    try { referrerHost = document.referrer ? new URL(document.referrer).hostname : ''; } catch (e) {}
    if (referrerHost === location.hostname) referrerHost = '';

    var visit = { lead_source: describeSource(params, referrerHost), landing_page: location.pathname };
    ['gclid', 'utm_source', 'utm_medium', 'utm_campaign', 'utm_term'].forEach(function (key) {
      if (params.get(key)) visit[key] = params.get(key);
    });
    try { sessionStorage.setItem('lg_visit', JSON.stringify(visit)); } catch (e) {}
    return visit;
  }

  var visit = visitDetails();

  document.querySelectorAll('form[action="/api/form/"]').forEach(function (form) {
    visit.submitted_from = location.pathname;
    Object.keys(visit).forEach(function (key) {
      if (form.elements[key]) return;
      var input = document.createElement('input');
      input.type = 'hidden';
      input.name = key;
      input.value = visit[key];
      form.appendChild(input);
    });
  });

  // Page forms: stay on the page. If the background send fails, fall back to a normal post,
  // which lands on /contact-us/?sent=true (or shows the error with our phone and email).
  document.querySelectorAll('form[data-lead-form]').forEach(function (form) {
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      var button = form.querySelector('[type="submit"]');
      button.disabled = true;
      button.textContent = 'Sending…';
      fetch(form.getAttribute('action'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/x-www-form-urlencoded', Accept: 'application/json' },
        body: new URLSearchParams(new FormData(form)).toString()
      }).then(function (response) {
        if (!response.ok) throw new Error(response.status);
        countLead(form.getAttribute('name'));
        var success = form.parentElement.querySelector('.form-success');
        form.style.display = 'none';
        success.classList.add('is-visible');
        success.setAttribute('tabindex', '-1');
        success.focus();
      }).catch(function () {
        form.submit();
      });
    });
  });

  // The contact form posts normally and comes back to /contact-us/?sent=true.
  // Count it once per browser session so a reload doesn't add a second lead.
  if (location.pathname === '/contact-us/' && new URLSearchParams(location.search).get('sent') === 'true') {
    var counted = false;
    try {
      counted = sessionStorage.getItem('lg_contact_sent') === '1';
      sessionStorage.setItem('lg_contact_sent', '1');
    } catch (e) {}
    if (!counted) countLead('contact');
  }

  document.addEventListener('click', function (e) {
    var link = e.target.closest && e.target.closest('a[href^="tel:"], a[href^="mailto:"]');
    if (!link) return;
    if (link.getAttribute('href').indexOf('tel:') === 0) {
      track(CALL_CONVERSION);
      event('click_to_call', { page_path: location.pathname });
    } else {
      event('click_to_email', { page_path: location.pathname });
    }
  });
})();
