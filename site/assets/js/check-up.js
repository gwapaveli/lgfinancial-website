// Financial Security Check-Up (/financial-security-check-up/).
// Shows one step at a time, then emails the answers to info@lgfinancial.ca through /api/form/
// as a short summary (top three, how secure they feel, things worth talking about) and the full answers.
(function () {
  'use strict';

  var form = document.getElementById('check-up-form');
  if (!form) return;
  var card = document.getElementById('enquiry');
  var steps = [].slice.call(form.querySelectorAll('.cu__step'));
  var count = card.querySelector('.cu__count');
  var bar = card.querySelector('.cu__bar span');
  var back = form.querySelector('[data-back]');
  var next = form.querySelector('[data-next]');
  var send = form.querySelector('[type="submit"]');
  var err = form.querySelector('.cu__err');
  var done = card.querySelector('.cu__done');
  var current = 0;

  form.noValidate = true;

  function show(i, move) {
    current = i = Math.max(0, Math.min(i, steps.length - 1));
    steps.forEach(function (s, j) { s.classList.toggle('is-active', j === i); });
    var last = i === steps.length - 1;
    count.textContent = last ? 'Last step' : 'Step ' + (i + 1) + ' of ' + (steps.length - 1);
    bar.style.width = ((i + 1) / steps.length) * 100 + '%';
    back.hidden = i === 0;
    next.hidden = last;
    send.hidden = !last;
    err.hidden = true;
    if (move) {
      card.scrollIntoView({ block: 'start' });
      steps[i].querySelector('h2').focus({ preventScroll: true });
    }
  }

  next.addEventListener('click', function () { show(current + 1, true); });
  back.addEventListener('click', function () { show(current - 1, true); });

  // Enter in a box moves on instead of sending the form early.
  form.addEventListener('keydown', function (e) {
    if (e.key !== 'Enter' || e.target.tagName === 'TEXTAREA' || e.target.tagName === 'BUTTON') return;
    e.preventDefault();
    if (current < steps.length - 1) show(current + 1, true);
    else form.requestSubmit ? form.requestSubmit() : send.click();
  });

  // Top three: once three are ticked, the others wait.
  var tops = [].slice.call(form.querySelectorAll('input[name="top_three"]'));
  form.addEventListener('change', function (e) {
    if (e.target.name !== 'top_three') return;
    var n = tops.filter(function (t) { return t.checked; }).length;
    tops.forEach(function (t) { t.disabled = !t.checked && n >= 3; });
  });

  function clean(s) { return s.replace(/\s+/g, ' ').trim(); }

  function answerOf(q) {
    var picks = [].slice.call(q.querySelectorAll('input:checked')).map(function (i) { return i.value; });
    if (picks.length) return picks.join(', ');
    return [].slice.call(q.querySelectorAll('input[type="text"], textarea')).map(function (i) {
      var v = clean(i.value);
      if (!v || !i.hasAttribute('data-money')) return v;
      if (/^\$?[\d,]+$/.test(v)) return '$' + Number(v.replace(/\D/g, '')).toLocaleString('en-CA');
      return v;
    }).filter(Boolean).join(', ');
  }

  function build() {
    var sections = [];
    var scores = [];
    steps.forEach(function (step, n) {
      if (step.hasAttribute('data-contact')) return;
      var title = step.getAttribute('data-title');
      var rows = [];
      step.querySelectorAll('.cu-q').forEach(function (q) {
        var a = answerOf(q);
        if (!a) return;
        var label = clean(q.querySelector('legend, label').textContent);
        if (q.classList.contains('cu-rate')) {
          scores.push({ title: title, n: +a });
          a += ' of 5';
        }
        rows.push(label + (/[?:]$/.test(label) ? ' ' : ': ') + a);
      });
      if (rows.length) sections.push((n + 1) + '. ' + title.toUpperCase() + '\n' + rows.join('\n'));
    });

    var summary = [];
    var top = tops.filter(function (t) { return t.checked; }).map(function (t) { return t.value; });
    if (top.length) summary.push('Top three: ' + top.join(', '));
    if (scores.length) {
      scores.sort(function (a, b) { return a.n - b.n; });
      summary.push('How secure they feel, lowest first (1 = not at all, 5 = very): ' +
        scores.map(function (s) { return s.title + ' ' + s.n; }).join(', '));
    }
    var flags = [].slice.call(form.querySelectorAll('[data-flag]:checked')).map(function (i) { return '• ' + i.getAttribute('data-flag'); });
    if (flags.length) summary.push('Worth talking about:\n' + flags.join('\n'));
    var worry = clean(form.elements.worry.value);
    if (worry) summary.push('Biggest money worry: "' + worry + '"');

    var data = {
      'form-name': 'check-up',
      'bot-field': form.elements['bot-field'].value,
      name: clean(form.elements.name.value),
      phone: clean(form.elements.phone.value),
      email: clean(form.elements.email.value),
      'best time to call': answerOf(form.querySelector('input[name="best_time"]').closest('.cu-q')),
      newsletter: form.elements.newsletter.checked ? 'Yes, send the newsletter' : '',
      summary: summary.join('\n\n') || 'They skipped the questions.',
      answers: sections.join('\n\n')
    };
    // Where the visit came from (added to the form by lead-tracking.js).
    [].slice.call(form.querySelectorAll('input[type="hidden"]')).forEach(function (i) {
      if (!(i.name in data)) data[i.name] = i.value;
    });
    return data;
  }

  function finish(name) {
    form.hidden = true;
    card.querySelector('.cu__top').hidden = true;
    done.querySelector('[data-name]').textContent = name ? ', ' + name.split(' ')[0] : '';
    done.hidden = false;
    card.scrollIntoView({ block: 'start' });
    done.focus({ preventScroll: true });
  }

  form.addEventListener('submit', function (e) {
    e.preventDefault();
    if (current < steps.length - 1) return show(current + 1, true);
    if (!form.reportValidity()) return;
    var data = build();
    send.disabled = true;
    send.textContent = 'Sending…';
    err.hidden = true;
    fetch(form.getAttribute('action'), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify(data)
    }).then(function (response) {
      if (!response.ok) throw new Error(response.status);
      if (window.lgCountLead) window.lgCountLead('check-up');
      finish(data.name);
    }).catch(function () {
      send.disabled = false;
      send.textContent = 'Call Me Back';
      err.hidden = false;
    });
  });

  // A browser that sent the form the plain way comes back here with ?sent=true.
  if (new URLSearchParams(location.search).get('sent') === 'true') finish('');
  else show(0, false);
})();
