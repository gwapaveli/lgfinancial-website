// Website form handler (replaces Netlify Forms after the move to Vercel).
// Every form on the site posts here. We email the submission to info@lgfinancial.ca
// (the Join the Team form goes to goran@lgfinancial.ca instead), then send the visitor to the thank-you page (or answer JSON for the corporate-tax page,
// which submits in the background).
//
// Needs one environment variable in Vercel: RESEND_API_KEY.

const SITE = "LG Financial";
const TO = ["info@lgfinancial.ca"];
const FROM = process.env.FORM_FROM || "LG Financial Website <forms@send.lacicgroup.com>";
const DEFAULT_SUBJECT = "New website inquiry from lgfinancial.ca contact form";
// `thanks` is the fallback page for browsers that post normally; page forms normally confirm in place.
// `to` sends a form somewhere other than info@. `subject` can be a function of the form's fields.
const oneLine = (s) => String(s || "").replace(/\s+/g, " ").trim().slice(0, 80);
const FORMS = {
  contact: { subject: DEFAULT_SUBJECT, thanks: "/contact-us/?sent=true" },
  "corporate-tax-lead": { subject: DEFAULT_SUBJECT, thanks: "/corporate-tax-planning/?sent=true" },
  "life-insurance-lead": { subject: "New life insurance enquiry from lgfinancial.ca", thanks: "/contact-us/?sent=true" },
  "group-benefits-lead": { subject: "New group benefits enquiry from lgfinancial.ca", thanks: "/contact-us/?sent=true" },
  "tax-planning-lead": { subject: "New corporate tax planning enquiry from lgfinancial.ca", thanks: "/contact-us/?sent=true" },
  "financial-planning-lead": { subject: "New financial planning enquiry from lgfinancial.ca", thanks: "/contact-us/?sent=true" },
  "check-up": { subject: "New Financial Security Check-Up from lgfinancial.ca", thanks: "/financial-security-check-up/?sent=true" },
  "join-the-team": {
    subject: (data) => `Join the Team: ${oneLine(data.role) || "role not chosen"}`,
    to: ["goran@lgfinancial.ca"],
    thanks: "/join-the-team/?sent=true",
  },
};
const SKIP = new Set(["form-name", "bot-field", "subject"]);

const escape = (s) =>
  String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

// A field sent more than once (several ticked boxes with one name) becomes one line: "a, b".
const joinRepeats = (body) =>
  Object.fromEntries(Object.entries(body).map(([k, v]) => [k, Array.isArray(v) ? v.join(", ") : v]));

async function readBody(req) {
  if (req.body && typeof req.body === "object") return joinRepeats(req.body);
  const chunks = [];
  let size = 0;
  for await (const chunk of req) {
    size += chunk.length;
    if (size > 100_000) throw new Error("too large");
    chunks.push(chunk);
  }
  const raw = Buffer.concat(chunks).toString("utf8");
  const type = req.headers["content-type"] || "";
  if (type.includes("application/json")) return JSON.parse(raw || "{}");
  const out = {};
  for (const [k, v] of new URLSearchParams(raw)) out[k] = Object.hasOwn(out, k) ? `${out[k]}, ${v}` : v;
  return out;
}

module.exports = async (req, res) => {
  if (req.method !== "POST") {
    res.setHeader("Allow", "POST");
    return res.status(405).send("Method not allowed");
  }
  const wantsJson = (req.headers.accept || "").includes("application/json");
  let data;
  const done = (status, message) => {
    if (wantsJson) return res.status(status).json({ ok: status < 400, message });
    if (status < 400) return res.redirect(303, FORMS[data && data["form-name"]]?.thanks || "/");
    return res.status(status).send(message);
  };

  try {
    data = await readBody(req);
  } catch {
    return done(400, "Could not read the form.");
  }

  const form = data["form-name"];
  if (!Object.hasOwn(FORMS, form)) return done(400, "Unknown form.");
  // Honeypot: bots fill the hidden field. Pretend it worked, send nothing.
  if (data["bot-field"]) return done(200, "ok");

  const fields = Object.entries(data).filter(([k, v]) => !SKIP.has(k) && String(v).trim() !== "");
  if (!fields.length) return done(400, "The form was empty.");

  const rows = fields
    .map(([k, v]) => `<tr><td style="padding:6px 12px 6px 0;color:#555;vertical-align:top"><b>${escape(k)}</b></td><td style="padding:6px 0;white-space:pre-wrap">${escape(v)}</td></tr>`)
    .join("");
  const html = `<p>New submission from the <b>${escape(form)}</b> form on the ${SITE} website.</p><table style="border-collapse:collapse;font-family:Arial,sans-serif;font-size:14px">${rows}</table>`;
  const text = `New submission from the ${form} form on the ${SITE} website.\n\n` + fields.map(([k, v]) => `${k}: ${v}`).join("\n");

  const { subject: makeSubject } = FORMS[form];
  const subject = typeof makeSubject === "function" ? makeSubject(data) : makeSubject;
  const email = typeof data.email === "string" && /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(data.email) ? data.email : undefined;

  const r = await fetch("https://api.resend.com/emails", {
    method: "POST",
    headers: { Authorization: `Bearer ${process.env.RESEND_API_KEY}`, "Content-Type": "application/json" },
    body: JSON.stringify({ from: FROM, to: FORMS[form].to || TO, subject, html, text, ...(email && { reply_to: email }) }),
  });
  if (!r.ok) {
    console.error("form email failed", form, r.status, await r.text());
    return done(502, "Sorry, your message didn't go through. Please email info@lgfinancial.ca or call us.");
  }
  console.log("form email sent", form);
  return done(200, "ok");
};
