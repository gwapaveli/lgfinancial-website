// Used by /estate-tax-calculator/ and /estate-planning/. Update the yearly amounts here every January.
// Estate tax at death, Ontario, 2026 rules. Sources: see the estate pages section of the planning sources.
var LCGE = 1275000;      // 2026 lifetime capital gains exemption, per person
var INCLUSION = 0.5;     // half of a capital gain is taxed
function probateTax(v) { return v <= 50000 ? 0 : Math.ceil((v - 50000) / 1000) * 15; } // Ontario: $15 per $1,000 or part, above $50,000
function estate(a, factor, people, deductions, rate, secondWill) {
  var sh = a.shNow * factor, pr = a.prNow * factor, iv = a.ivNow * factor, rr = a.rrNow * factor;
  var gSh = Math.max(0, sh - a.shCost), gPr = Math.max(0, pr - a.prCost), gIv = Math.max(0, iv - a.ivCost);
  var ex = Math.min(gSh, people * LCGE);
  var left = gSh - ex + gPr + gIv;
  var ded = Math.min(deductions, left);
  var cg = (left - ded) * INCLUSION * rate;
  var rrTax = rr * rate;
  var probate = probateTax(pr + iv + (secondWill ? 0 : sh));
  var value = sh + pr + iv + rr;
  var total = cg + rrTax + probate;
  return { sh: sh, pr: pr, iv: iv, rr: rr, gSh: gSh, gPr: gPr, gIv: gIv, gain: gSh + gPr + gIv, ex: ex, ded: ded,
           cg: cg, rrTax: rrTax, probate: probate, value: value, total: total, keep: value - total };
}
