"use strict";
const $ = id => document.getElementById(id);
const clamp = (n, lo, hi) => Math.min(hi, Math.max(lo, n));

/* ---------- Pay ---------- */
const steps = (list, income) => list.reduce((sum, [from, rate], i) => {
  const to = i + 1 < list.length ? list[i + 1][0] : Infinity;
  return sum + Math.max(0, Math.min(income, to) - from) * rate;
}, 0);

function fedBasic(income, f) {
  const lo = f.steps[3][0], hi = f.steps[4][0];
  return f.basic - (f.basic - f.basicLow) * clamp((income - lo) / (hi - lo), 0, 1);
}

// gross: pay from a job. more: { year, side (self-employed profit), rrsp, deduct, donations, medical, tuition }
function pay(gross, code, more = {}) {
  const R = RATES.years[more.year || RATES.now], p = R.prov[code], qc = code === "QC", c = qc ? R.qpp : R.cpp;
  const side = more.side || 0, all = gross + side, low = p.steps[0][1], fedLow = R.fed.steps[0][1];
  const first = n => Math.max(0, Math.min(n, c.top) - c.free), second = n => Math.max(0, Math.min(n, c.top2) - c.top);
  const counted = first(gross), cpp2 = second(gross) * c.rate2;
  const pension = counted * c.rate + cpp2;
  const ei = Math.min(gross, R.ei.top) * (qc ? R.ei.quebec : R.ei.rate);
  const qpip = qc ? Math.min(gross, R.qpip.top) * R.qpip.rate : 0;

  // Self-employed people pay both halves of the pension plan. The employer half comes off their income.
  const own = first(all) - counted, own2 = (second(all) - second(gross)) * c.rate2 * 2;
  const ownBirth = qc ? Math.min(all, R.qpip.top) - Math.min(gross, R.qpip.top) : 0;
  const ownPension = own * c.rate * 2 + own2 + ownBirth * R.qpip.own;
  const ownOff = own * (c.extra * 2 + c.base) + own2 + ownBirth * (R.qpip.own - R.qpip.rate);

  const rrsp = clamp(more.rrsp || 0, 0, all);
  const income = Math.max(0, all - counted * c.extra - cpp2 - ownOff - rrsp - (more.deduct || 0));
  const credits = (counted + own) * c.base + ei + qpip + ownBirth * R.qpip.rate;
  const work = Math.min(gross, R.fed.work);

  const given = Math.min(more.donations || 0, income * .75), small = Math.min(200, given), rest = given - small;
  const split = (from, normal, high) => { const h = Math.min(rest, Math.max(0, income - from)); return h * high + (rest - h) * normal; };
  const medical = Math.max(0, (more.medical || 0) - Math.min(income * .03, RATES.medical));
  const gift = RATES.donate[code];

  let federal = steps(R.fed.steps, income) - fedLow * (fedBasic(income, R.fed) + credits + work + medical + (more.tuition || 0));
  federal = Math.max(0, federal - small * fedLow - split(R.fed.steps[4][0], R.fed.steps[3][1], R.fed.steps[4][1]));
  if (qc) federal *= 1 - R.fed.quebecCut;

  const giftOff = small * gift[0] + split(gift[2] || Infinity, gift[1], gift[3] || 0);
  let local;
  if (qc) {
    const taxed = Math.max(0, income - Math.min(all * R.quebecWork.rate, R.quebecWork.top));
    local = Math.max(0, steps(p.steps, taxed) - low * p.basic - giftOff - .2 * Math.max(0, (more.medical || 0) - income * .03));
  } else {
    let basic = p.basic;
    if (code === "YT") basic = fedBasic(income, R.fed);
    if (code === "MB") basic *= 1 - clamp((income - 200000) / 200000, 0, 1);
    local = Math.max(0, steps(p.steps, income) - low * (basic + credits + medical + (code === "YT" ? work : 0)) - giftOff);
    if (code === "ON") {
      const o = R.ontario;
      local += o.surtax.reduce((s, [from, rate]) => s + Math.max(0, local - from) * rate, 0);
      local -= clamp(2 * o.reduction - local, 0, local);
      const band = o.health.filter(b => income > b[0]).pop();
      if (band) local += Math.min(band[2], band[1] + (income - band[0]) * band[3]);
    }
    if (code === "BC") local -= clamp(R.bc.reduction - Math.max(0, income - R.bc.from) * R.bc.rate, 0, local);
  }
  const payroll = gross * (p.payroll || 0);
  return { gross, federal, local, pension, ei, qpip, payroll, ownPension, rrsp, income, net: all - federal - local - pension - ei - qpip - payroll - ownPension - rrsp };
}

/* ---------- Benefits and savings ---------- */
function childBenefit(young, old, income) {
  const b = RATES.ccb, n = Math.min(4, young + old) - 1;
  if (n < 0) return 0;
  const cut = income <= b.from ? 0 : income <= b.from2 ? (income - b.from) * b.cut[n] : b.base[n] + (income - b.from2) * b.cut2[n];
  return Math.max(0, young * b.young + old * b.old - cut);
}
const tfsaRoom = (born, since) => Object.entries(RATES.tfsa).reduce((s, [year, limit]) => s + (year >= born + 18 && year >= since ? limit : 0), 0);
function grow(start, monthly, rate, years) {
  const i = rate / 1200, n = years * 12;
  return start * Math.pow(1 + i, n) + (i ? monthly * (Math.pow(1 + i, n) - 1) / i : monthly * n);
}
function payOff(owed, rate, monthly) {
  const i = rate / 1200; let left = owed, months = 0, interest = 0;
  if (monthly <= owed * i) return null;
  while (left > .005 && months < 1200) { const add = left * i; interest += add; left = Math.max(0, left + add - monthly); months++; }
  return left > .005 ? null : { months, interest };
}

/* ---------- Loans ---------- */
// Canadian fixed-rate mortgages compound twice a year; car loans compound monthly.
const perPayment = (yearly, times, compounds) => Math.pow(1 + yearly / 100 / compounds, compounds / times) - 1;
const payment = (owed, i, n) => i ? owed * i / (1 - Math.pow(1 + i, -n)) : owed / n;

function insurance(price, down, years) {
  const share = down / price;
  if (share >= .2) return 0;
  const rate = share >= .15 ? .028 : share >= .1 ? .031 : .04;
  return (price - down) * (rate + (years > 25 ? .002 : 0));
}
const leastDown = price => price >= 1500000 ? price * .2 : price <= 500000 ? price * .05 : 25000 + (price - 500000) * .1;

function mortgage(price, down, rate, years, often) {
  const premium = insurance(price, down, years), owed = price - down + premium;
  const monthly = payment(owed, perPayment(rate, 12, 2), years * 12);
  if (often === "month") return { premium, owed, each: monthly, interest: monthly * years * 12 - owed, years };
  const i = perPayment(rate, 26, 2);
  if (often === "two") { const each = payment(owed, i, years * 26); return { premium, owed, each, interest: each * years * 26 - owed, years }; }
  const each = monthly / 2, n = i ? -Math.log(1 - owed * i / each) / Math.log(1 + i) : owed / each;
  return { premium, owed, each, interest: each * n - owed, years: n / 26 };
}

/* ---------- Page ---------- */
const whole = new Intl.NumberFormat("en-CA", { style: "currency", currency: "CAD", maximumFractionDigits: 0 });
const exact = new Intl.NumberFormat("en-CA", { style: "currency", currency: "CAD" });
const num = (id, top = 1e8) => { const v = parseFloat(($(id).value || "").replace(/[^\d.]/g, "")); return isFinite(v) ? Math.min(v, top) : 0; };
const make = (tag, text, cls) => { const n = document.createElement(tag); if (text != null) n.textContent = text; if (cls) n.className = cls; return n; };
const placeName = code => (code === "NT" ? "the " : "") + RATES.places[code].name;

function show(big, text) { $("big").textContent = big; $("said").textContent = text; }
function warn(text) { $("note").textContent = text || ""; $("note").hidden = !text; }

// parts: [label, amount, colour class]
function strip(parts) {
  const total = parts.reduce((s, p) => s + p[1], 0);
  $("strip").replaceChildren(...parts.filter(p => p[1] > 0).map(([label, amount, cls]) => {
    const share = amount / total, n = make("span", null, cls);
    n.style.flexGrow = share;
    if (share > .13) n.append(make("b", Math.round(share * 100) + "%"), make("i", label));
    return n;
  }));
  $("strip").setAttribute("aria-label", parts.filter(p => p[1] > 0).map(p => `${p[0]} ${Math.round(p[1] / total * 100)}%`).join(", "));
}
// rows: [label, [cells], colour class, strong]
function table(head, rows) {
  const top = make("tr"); top.append(...head.map(h => { const c = make("th", h); c.scope = "col"; return c; }));
  $("lines").tHead.replaceChildren(top);
  $("lines").tBodies[0].replaceChildren(...rows.map(([label, cells, cls, strong]) => {
    const tr = make("tr", null, strong ? "strong" : ""), th = make("th"); th.scope = "row";
    if (cls) th.append(make("span", null, "dot " + cls)); th.append(label);
    tr.append(th, ...cells.map(c => make("td", c))); return tr;
  }));
}

function showPay(gross, code, hours) {
  if (!gross) { show("$0", "Type your pay above to see what you keep."); strip([]); table([], []); warn(); return; }
  const more = { rrsp: $("rrsp") ? num("rrsp") : 0 }, r = pay(gross, code, more), p = RATES.places[code], qc = code === "QC";
  show(whole.format(r.net), `a year in your pocket. That’s ${exact.format(r.net / 26)} every two weeks` + (hours ? `, or ${exact.format(r.net / hours)} an hour.` : "."));
  const parts = [["You keep", r.net, "keep"], ["Federal tax", r.federal, "fed"], [`${p.name} tax`, r.local, "prov"], [qc ? "Quebec Pension Plan (QPP)" : "Canada Pension Plan (CPP)", r.pension, "cpp"], ["Employment Insurance (EI)", r.ei, "ei"], ["Parental insurance (QPIP)", r.qpip, "more"], ["Payroll tax", r.payroll, "more"], ["Your RRSP", r.rrsp, "save"]];
  strip(parts);
  const cells = v => [v, v / 12, v / 26].map(n => whole.format(n));
  table(["", "Year", "Month", "2 weeks"], [["Before tax", cells(gross)], ...parts.slice(1).filter(x => x[1] > 0).map(x => [x[0], cells(x[1]), x[2]]), ["You keep", cells(r.net), "keep", true]]);
  const extra = pay(gross + 1000, code, more).net - r.net;
  warn(`If you got a $1,000 raise, you’d keep about ${whole.format(extra)} of it.`);
  const list = $("places");
  if (list) {
    const all = [...list.children].map(li => [li, pay(gross, li.dataset.code).net]).sort((a, b) => b[1] - a[1]);
    for (const [li, net] of all) { li.querySelector("b").textContent = whole.format(net); li.querySelector("i").style.width = net / gross * 100 + "%"; li.classList.toggle("on", li.dataset.code === code); }
    list.append(...all.map(a => a[0])); $("places-pay").textContent = whole.format(gross);
  }
}

const pages = {
  pay() {
    const per = $("per").value, hours = clamp(num("hours") || 40, 1, 100); $("hours-part").hidden = per !== "hour";
    showPay(num("amount") * { year: 1, month: 12, two: 26, week: 52, hour: hours * 52 }[per], $("prov").value, per === "hour" ? hours * 52 : 0);
  },
  hourly() {
    const hours = clamp(num("hours"), 0, 100), weeks = clamp(num("weeks"), 0, 52), gross = num("amount") * hours * weeks;
    showPay(gross, $("prov").value, hours * weeks);
    if (gross) show(whole.format(gross), `a year before tax. After tax you keep about ${whole.format(pay(gross, $("prov").value).net)}, or ${exact.format(pay(gross, $("prov").value).net / hours / weeks)} an hour.`);
  },
  sales() {
    const typed = num("amount"), code = $("prov").value, taxes = RATES.places[code].sales, rate = taxes.reduce((s, t) => s + t[1], 0) / 100;
    const before = $("way").value === "add" ? typed : typed / (1 + rate), total = before * (1 + rate);
    const adding = $("way").value === "add";
    show(exact.format(adding ? total : before), adding ? `is what you pay in ${placeName(code)}, with ${exact.format(total - before)} in tax.` : `was the price before tax in ${placeName(code)}. The tax was ${exact.format(total - before)}.`);
    const parts = [["Price", before, "keep"], ...taxes.map(([n, r], i) => [`${n} (${r}%)`, before * r / 100, i ? "prov" : "fed"])];
    strip(parts); table(["", "Amount"], [...parts.map(x => [x[0], [exact.format(x[1])], x[2]]), ["Total", [exact.format(total)], "", true]]);
  },
  mortgage() {
    const price = num("amount"), down = Math.min(num("down"), price), rate = Math.min(num("rate"), 30), years = +$("years").value, often = $("often").value;
    if (!price || down >= price) { show("$0", price ? "You’d own it outright, with no mortgage." : "Type a home price above."); strip([]); table([], []); warn(); return; }
    const least = leastDown(price);
    const m = mortgage(price, down, rate, years, often), up = mortgage(price, down, rate + 1, years, often);
    show(exact.format(m.each), often === "month" ? "a month." : "every two weeks.");
    const parts = [["Home loan", price - down, "keep"], ["Mortgage insurance", m.premium, "ei"], ["Interest", m.interest, "fed"]];
    strip(parts);
    table(["", "Amount"], [["Down payment", [whole.format(down)]], ...parts.filter(x => x[1] > 0).map(x => [x[0], [whole.format(x[1])], x[2]]), ["Total you pay back", [whole.format(m.owed + m.interest)], "", true], ["Paid off in", [m.years.toFixed(1).replace(".0", "") + " years"]]]);
    const text = [];
    if (down < least - .5) text.push(`The smallest down payment allowed on this price is ${whole.format(least)}.`);
    else if (down < price * .2 && years > 25) text.push("With less than 20% down, 30 years is only for first-time buyers and newly built homes.");
    text.push(`If the rate were one point higher, you’d pay ${exact.format(up.each)}.`);
    warn(text.join(" "));
  },
  car() {
    const price = num("amount"), code = $("prov").value, tax = price * RATES.places[code].sales.reduce((s, t) => s + t[1], 0) / 100;
    const down = Math.min(num("down"), price + tax), rate = Math.min(num("rate"), 60), n = $("years").value * 12, owed = price + tax - down;
    const each = payment(owed, rate / 1200, n), interest = each * n - owed;
    show(exact.format(each), `a month for ${n} months.`);
    strip([["Borrowed", owed, "keep"], ["Interest", interest, "fed"]]);
    table(["", "Amount"], [["Car price", [whole.format(price)]], ["Sales tax", [whole.format(tax)]], ["Down payment", ["−" + whole.format(down)]], ["Borrowed", [whole.format(owed)], "keep"], ["Interest", [whole.format(interest)], "fed"], ["Total cost of the car", [whole.format(price + tax + interest)], "", true]]);
  },
  tip() {
    const bill = num("amount"), tip = bill * Math.min(num("rate"), 100) / 100, n = clamp(Math.round(num("ways")) || 1, 1, 100), each = Math.ceil((bill + tip) / n * 100 - 1e-6) / 100;
    show(exact.format(each), n > 1 ? "each." : "in total.");
    const parts = [["Bill", bill, "keep"], ["Tip", tip, "ei"]];
    strip(parts); table(["", "Amount"], [...parts.map(x => [x[0], [exact.format(x[1])], x[2]]), ["Total", [exact.format(bill + tip)], "", true]]);
  },
  refund() {
    const gross = num("amount"), code = $("prov").value, held = num("held"), year = RATES.now - 1, side = num("side");
    if (!gross && !side) { show("$0", "Type what you were paid in " + year + " above."); strip([]); table([], []); warn(); return; }
    const deduct = num("fhsa") + num("dues") + Math.min(num("care"), (gross + side) * 2 / 3);
    const more = { year, side, rrsp: num("rrsp"), deduct, donations: num("donations"), medical: num("medical"), tuition: num("tuition") };
    const bill = o => { const r = pay(gross, code, o); return r.federal + r.local + r.ownPension; };
    const tax = bill(more), saved = bill({ year, side }) - tax, back = held - tax;
    show(whole.format(Math.abs(back)), back >= 0 ? "is about what you’d get back." : "is about what you’d still have to pay.");
    strip(back >= 0 ? [["Tax for the year", tax, "fed"], ["Refund", back, "keep"]] : [["Already paid", held, "keep"], ["Still to pay", -back, "fed"]]);
    const rows = [["Tax taken from your pay", [whole.format(held)]], ["Your tax for " + year, [whole.format(tax)], "fed"]];
    if (side) rows.push(["Of that, pension plan on your own business", [whole.format(pay(gross, code, more).ownPension)]]);
    if (saved > .5) rows.push(["What your deductions and credits saved you", [whole.format(saved)]]);
    // Tuition only lowers tax. Whatever isn't needed to bring federal tax to zero is kept for later years.
    const fed = RATES.years[year].fed, before = pay(gross, code, { ...more, tuition: 0 }).federal / (code === "QC" ? 1 - fed.quebecCut : 1);
    const used = Math.min(more.tuition, before / fed.steps[0][1]), kept = more.tuition - used;
    if (more.tuition) rows.push(["Tuition used this year", [whole.format(used)]], ["Tuition left for later years", [whole.format(kept)]]);
    rows.push([back >= 0 ? "Refund" : "Still to pay", [whole.format(Math.abs(back))], back >= 0 ? "keep" : "", true]);
    table(["", "Amount"], rows);
    const next = tax - bill({ ...more, rrsp: more.rrsp + 1000 }), text = [];
    if (next > 1) text.push(`Putting $1,000 ${more.rrsp ? "more " : ""}in your RRSP by March 1, ${RATES.now} would save you about ${whole.format(next)} in tax.`);
    if (kept > .5) text.push("Your federal tax is zero, so you don’t need the rest of your tuition this year. It isn’t paid out as cash, but you can save it for a year when you owe tax.");
    if (code === "QC") text.push("You file two returns in Quebec, one for Canada and one for Quebec. This is both together.");
    warn(text.join(" "));
  },
  rrsp() {
    const gross = num("amount"), code = $("prov").value, put = Math.min(num("rrsp"), gross), year = RATES.now - 1, bill = v => { const r = pay(gross, code, { year, rrsp: v }); return r.federal + r.local; };
    const saved = bill(0) - bill(put);
    if (!put) { show("$0", "Type your pay and what you’d put in."); strip([]); table([], []); warn(); return; }
    show(whole.format(saved), `less tax for ${year}. You save ${whole.format(put)}, but it only costs you ${whole.format(put - Math.round(saved))}.`);
    strip([["What it costs you", put - saved, "prov"], ["Tax you save", saved, "keep"]]);
    const tries = [...new Set([1000, 2500, 5000, 10000, 20000, put])].filter(v => v <= gross).sort((a, b) => a - b);
    table(["You put in", "Tax saved", "Real cost"], tries.map(v => [whole.format(v), [whole.format(bill(0) - bill(v)), whole.format(v - Math.round(bill(0) - bill(v)))], "", v === put]));
    warn(put > Math.min(gross * .18, RATES.rrsp[year]) ? `That may be more than your limit. You can add 18% of the year before’s pay, up to ${whole.format(RATES.rrsp[year])}, plus any room left from earlier years. Check your limit in CRA My Account.` : "");
  },
  self() {
    const side = num("amount"), code = $("prov").value, job = num("job"), year = $("year").value;
    if (!side) { show("$0", "Type your profit above."); strip([]); table([], []); warn(); return; }
    const before = pay(job, code, { year }), r = pay(job, code, { year, side }), tax = r.federal + r.local - before.federal - before.local, aside = tax + r.ownPension;
    show(whole.format(aside), `to set aside for ${year}. That’s about ${Math.ceil(aside / side * 100)}% of your profit.`);
    strip([["Yours to keep", side - aside, "keep"], ["Income tax", tax, "fed"], [code === "QC" ? "QPP and QPIP" : "CPP", r.ownPension, "cpp"]]);
    const row = v => [whole.format(v), whole.format(v / 12)];
    table(["", "Year", "Month"], [["Profit", row(side)], ["Income tax on it", row(tax), "fed"], [code === "QC" ? "Quebec Pension Plan and parental insurance" : "Canada Pension Plan, both halves", row(r.ownPension), "cpp"], ["Yours to keep", row(side - aside), "keep", true]]);
    warn(side > 30000 ? "Once your sales pass $30,000 in a year, you usually have to register for GST/HST and charge it." : "");
  },
  child() {
    const young = Math.min(20, Math.floor(num("young"))), old = Math.min(20, Math.floor(num("old"))), income = num("amount"), year = childBenefit(young, old, income);
    if (!(young + old)) { show("$0", "Type how many children you have."); strip([]); table([], []); warn(); return; }
    const most = childBenefit(young, old, 0);
    show(exact.format(year / 12), "a month, tax free.");
    strip([["You get", year, "keep"], ["Reduced for income", most - year, "more"]]);
    table(["", "Year", "Month"], [["The most for your family", [whole.format(most), whole.format(most / 12)]], ["Reduced for income", [whole.format(most - year), whole.format((most - year) / 12)], "more"], ["You get", [whole.format(year), whole.format(year / 12)], "keep", true]]);
    const lower = childBenefit(young, old, Math.max(0, income - 1000)) - year;
    warn(lower > 1 ? `Every $1,000 a parent puts in an RRSP lowers your family income, and adds about ${whole.format(lower)} to a year of this benefit.` : "");
  },
  ei() {
    const week = num("amount"), long = $("kind").value === "long", rate = long ? .33 : .55, top = long ? RATES.eiPay.extended : RATES.eiPay.top, gets = Math.min(week * rate, top);
    show(whole.format(gets), "a week, before tax.");
    strip([["EI pays", gets, "keep"], ["Pay you lose", Math.max(0, week - gets), "more"]]);
    table(["", "Amount"], [["Your usual week", [whole.format(week)]], [`${Math.round(rate * 100)}% of it`, [whole.format(week * rate)]], ["EI each week", [whole.format(gets)], "keep", true], ["EI every two weeks", [whole.format(gets * 2)]]]);
    warn(week * rate > top ? `The most anyone gets on a claim starting in ${RATES.now} is ${whole.format(top)} a week.` : "");
  },
  tfsa() {
    const born = num("born", 3000), since = num("since", 3000), used = num("amount");
    if (born < 1900 || born > RATES.now || since > RATES.now) { show("$0", "Type the years as four digits, like 1995."); strip([]); table([], []); warn(); return; }
    const total = tfsaRoom(born, since), left = total - used;
    show(whole.format(Math.max(0, left)), left >= 0 ? `of TFSA room in ${RATES.now}.` : "of room left.");
    strip([["Used", Math.min(used, total), "prov"], ["Room left", Math.max(0, left), "keep"]]);
    table(["", "Amount"], [["All your room so far", [whole.format(total)]], ["You’ve put in", [whole.format(used)], "prov"], ["Room left", [whole.format(Math.max(0, left))], "keep", true]]);
    warn(left < 0 ? `You may be over your limit by ${whole.format(-left)}. The CRA charges 1% a month on the extra, so check your record and take it out soon.` : total ? "" : `Your TFSA room starts the year you turn 18.`);
  },
  savings() {
    const start = num("amount"), monthly = num("monthly"), rate = Math.min(num("rate"), 30), years = clamp(Math.floor(num("years")), 0, 60), end = grow(start, monthly, rate, years), put = start + monthly * 12 * years;
    show(whole.format(end), `after ${years} year${years === 1 ? "" : "s"}.`);
    strip([["You put in", put, "prov"], ["Growth", end - put, "keep"]]);
    const marks = [...new Set([1, 5, 10, 20, 30, years])].filter(y => y && y <= years).sort((a, b) => a - b);
    table(["After", "You put in", "You have"], marks.map(y => [y === 1 ? "1 year" : y + " years", [whole.format(start + monthly * 12 * y), whole.format(grow(start, monthly, rate, y))], "", y === years]));
  },
  debt() {
    const owed = num("amount"), rate = Math.min(num("rate"), 100), monthly = num("monthly"), r = payOff(owed, rate, monthly);
    const say = n => { const y = Math.floor(n / 12), m = n % 12; return [y ? y + (y === 1 ? " year" : " years") : "", m ? m + (m === 1 ? " month" : " months") : ""].filter(Boolean).join(" and "); };
    if (!owed) { show("$0", "Type what you owe above."); strip([]); table([], []); warn(); return; }
    if (!r) { show("Never", "at this rate. Your payment doesn’t cover the interest."); strip([]); table([], []); warn(`Interest alone is about ${exact.format(owed * rate / 1200)} a month. Pay more than that to start clearing the debt.`); return; }
    show(r.months + (r.months === 1 ? " month" : " months"), "until it’s gone" + (r.months > 12 ? `. That’s ${say(r.months)}.` : "."));
    strip([["What you owe", owed, "prov"], ["Interest", r.interest, "fed"]]);
    table(["Each month", "Time", "Interest"], [0, 25, 50, 100, 200].map(x => [monthly + x, payOff(owed, rate, monthly + x), !x]).map(([m, q, on]) => [whole.format(m), [say(q.months), whole.format(q.interest)], "", on]));
    warn();
  },
  rent() {
    const rent = num("amount"), pays = [...document.querySelectorAll("#people input")].map(i => num(i.id)), all = pays.reduce((a, b) => a + b, 0);
    const colours = ["keep", "prov", "cpp", "fed", "ei", "more"];
    let left = Math.round(rent * 100);
    const shares = pays.map((p, i) => { const cents = i === pays.length - 1 ? left : Math.min(left, Math.round(rent * 100 * (all ? p / all : 1 / pays.length))); left -= cents; return cents / 100; });
    show(exact.format(shares[0]), `is person 1’s fair share of ${exact.format(rent)}.`);
    strip(shares.map((s, i) => ["Person " + (i + 1), s, colours[i]]));
    table(["", "Share by income", "Even split"], shares.map((s, i) => ["Person " + (i + 1), [exact.format(s), exact.format(rent / pays.length)], colours[i]]));
    $("add").disabled = pays.length >= 6; $("less").disabled = pays.length <= 2;
  }
};

const run = pages[document.body.dataset.calc];
// Make each box as wide as its number, measured in the same type. Kept in em so it still fits when the screen turns.
const ruler = make("span", null, "ruler");
const fit = i => { ruler.textContent = i.value || "0"; i.style.width = ruler.getBoundingClientRect().width / parseFloat(getComputedStyle(ruler).fontSize) + .75 + "em"; };
const tidy = i => { if (i.dataset.money === undefined || !i.value) return; const v = num(i.id); i.value = v.toLocaleString("en-CA", { minimumFractionDigits: v % 1 ? 2 : 0, maximumFractionDigits: 2 }); if (i.closest(".say")) fit(i); };
if (run) {
  const form = $("ask");
  form.addEventListener("submit", e => { e.preventDefault(); if (document.activeElement) document.activeElement.blur(); $("answer").scrollIntoView({ block: "nearest" }); });
  form.addEventListener("input", e => { if (e.target.closest(".say")) fit(e.target); run(); });
  form.addEventListener("change", e => { if (e.target.type === "text") tidy(e.target); run(); });
  form.addEventListener("focusin", e => { if (e.target.type === "text") e.target.select(); });
  if ($("add")) {
    $("add").onclick = () => {
      const n = document.querySelectorAll("#people li").length + 1, li = $("people").lastElementChild.cloneNode(true), input = li.querySelector("input"), label = li.querySelector("label");
      input.id = "pay" + n; input.value = "50,000"; label.htmlFor = input.id; label.textContent = `Person ${n} earns`; $("people").append(li); run(); input.focus();
    };
    $("less").onclick = () => { $("people").lastElementChild.remove(); run(); };
  }
  // On a phone, keep the extra boxes folded so the answer is in view.
  if (innerWidth < 800) form.querySelectorAll("details").forEach(d => { d.open = false; });
  form.querySelector(".say").append(ruler);
  const fitAll = () => form.querySelectorAll(".say input").forEach(fit);
  fitAll(); document.fonts.ready.then(fitAll); run();
}
