#!/usr/bin/env python3
"""Writes every page. Change the text here or the rates in rates.js, then run: python3 make-pages.py"""
import json
from html import escape
from pathlib import Path

NAME = "Loonie Math"
SITE = "https://looniemath.pages.dev"  # change this if the site gets another address
# Proves to Google Search Console that the site is ours. Keep it.
VERIFY = '\n<meta name="google-site-verification" content="YkO22oviM1tG976WOFwX5mRJ7NPsZsrnIWrN34kF9Ug">'
HERE = Path(__file__).parent
ALL = json.loads((HERE / "rates.js").read_text().split("=", 1)[1].strip().rstrip(";"))
YEAR = ALL["now"]; LAST = YEAR - 1
R = ALL["years"][str(YEAR)]
PROV = {c: {**ALL["places"][c], **p} for c, p in R["prov"].items()}
IN = {"NT": "the Northwest Territories"}
where = lambda c: IN.get(c, PROV[c]["name"])
slug = lambda c: PROV[c]["name"].lower().replace(" ", "-")
dollars = lambda n: f"${n:,.0f}"
cents = lambda n: f"${n:,.2f}"
pct = lambda r: f"{round(r * 100, 3):g}%"


# ---------- The same pay sums as calc.js, for the tables printed in the pages ----------
def clamp(n, lo, hi): return min(hi, max(lo, n))

def steps(rows, income):
    return sum(max(0, min(income, rows[i + 1][0] if i + 1 < len(rows) else 1e18) - low) * rate for i, (low, rate) in enumerate(rows))

def fed_basic(income):
    f = R["fed"]; lo, hi = f["steps"][3][0], f["steps"][4][0]
    return f["basic"] - (f["basic"] - f["basicLow"]) * clamp((income - lo) / (hi - lo), 0, 1)

def keep(gross, code):
    p, qc = PROV[code], code == "QC"; c = R["qpp"] if qc else R["cpp"]; f = R["fed"]
    counted = max(0, min(gross, c["top"]) - c["free"]); second = max(0, min(gross, c["top2"]) - c["top"]) * c["rate2"]
    ei = min(gross, R["ei"]["top"]) * R["ei"]["quebec" if qc else "rate"]
    qpip = min(gross, R["qpip"]["top"]) * R["qpip"]["rate"] if qc else 0
    income = max(0, gross - counted * c["extra"] - second); credits = counted * c["base"] + ei + qpip; work = min(gross, f["work"])
    federal = max(0, steps(f["steps"], income) - f["steps"][0][1] * (fed_basic(income) + credits + work)) * (1 - f["quebecCut"] if qc else 1)
    low = p["steps"][0][1]
    if qc:
        local = max(0, steps(p["steps"], max(0, income - min(gross * R["quebecWork"]["rate"], R["quebecWork"]["top"]))) - low * p["basic"])
    else:
        basic = fed_basic(income) if code == "YT" else p["basic"] * (1 - clamp((income - 200000) / 200000, 0, 1) if code == "MB" else 1)
        local = max(0, steps(p["steps"], income) - low * (basic + credits + (work if code == "YT" else 0)))
        if code == "ON":
            o = R["ontario"]; local += sum(max(0, local - t) * r for t, r in o["surtax"]); local -= clamp(2 * o["reduction"] - local, 0, local)
            band = [b for b in o["health"] if income > b[0]]
            if band: b = band[-1]; local += min(b[2], b[1] + (income - b[0]) * b[3])
        if code == "BC":
            b = R["bc"]; local -= clamp(b["reduction"] - max(0, income - b["from"]) * b["rate"], 0, local)
    return gross - federal - local - counted * c["rate"] - second - ei - qpip - gross * p.get("payroll", 0)


# ---------- Pieces ----------
COIN = '<svg viewBox="0 0 32 32" width="30" height="30" aria-hidden="true"><path fill="#f2b632" d="M16 1l7.5 2.7 5.2 6 1.3 8-2.9 7.4-6.2 5L16 31l-4.9-.9-6.2-5L2 17.700l1.300-8 5.200-6z"/><path fill="none" stroke="#0f5238" stroke-width="3" stroke-linecap="round" d="M10 12h12M10 20h12"/></svg>'
ICON = "data:image/svg+xml," + COIN.replace('"', "'").replace("<svg ", "<svg xmlns='http://www.w3.org/2000/svg' ").replace("#", "%23").replace("<", "%3C").replace(">", "%3E")
CSP = "default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; img-src 'self' data:; connect-src 'none'; base-uri 'none'; form-action 'none'"

GROUPS = [
    ("Tax season", [
        ("tax-season", f"Tax season {YEAR} guide", "Dates, what to gather and free ways to file"),
        ("tax-refund", "Tax refund", f"What you’d get back or owe for {LAST}"),
        ("rrsp", "RRSP tax savings", "How much tax a contribution saves you"),
        ("newcomer-taxes", "First tax return in Canada", "A guide for newcomers, students and workers"),
        ("self-employed", "Self-employed and gig tax", "How much to set aside from side work")]),
    ("Pay and benefits", [
        ("index", "Take-home pay", "What’s left after tax, CPP and EI, in every province"),
        ("hourly", "Hourly wage to salary", "What an hourly wage adds up to in a year"),
        ("child-benefit", "Canada Child Benefit", "Your monthly payment"),
        ("ei", "Employment Insurance", "What EI pays if you lose work or have a baby")]),
    ("Saving and debt", [
        ("tfsa", "TFSA room", "How much you can put in, also for newcomers"),
        ("rrsp-or-tfsa", "RRSP or TFSA?", "Which one to use first, with examples"),
        ("savings", "Savings growth", "What regular saving turns into"),
        ("debt", "Credit card and debt payoff", "When it’s gone and what it costs")]),
    ("Home, car and everyday", [
        ("mortgage", "Mortgage payment", "Payments, mortgage insurance and total interest"),
        ("car-loan", "Car loan", "The monthly payment, with sales tax included"),
        ("rent-split", "Fair rent split", "Share the rent by what each person earns"),
        ("sales-tax", "Sales tax", "Add GST, HST or PST, or take it back out"),
        ("tip", "Tip and bill split", "What each person pays")])]
href = lambda n: "./" if n == "index" else n + ".html"
clean = lambda n: "" if n == "index" else n

def field(i, value, label, money=True):
    return f'<input type="text" inputmode="decimal" autocomplete="off" id="{i}" value="{value}" aria-label="{label}"{" data-money" if money else ""}>'
def dollar(i, value, label): return f'<span class="nb">${field(i, value, label)}</span>'
def pick(i, options, label, on=None):
    return f'<select id="{i}" aria-label="{label}">' + "".join(f'<option value="{v}"{" selected" if v == on else ""}>{t}</option>' for v, t in options) + "</select>"
def province(on="ON"): return pick("prov", [(c, where(c)) for c in PROV], "Province or territory", on)
YEARS = lambda ns: [(n, f"{n} years") for n in ns]

ANSWER = '''<section class="wrap" id="answer" aria-label="Answer">
<noscript><p>This calculator needs JavaScript, which is turned off in your browser.</p></noscript>
<p class="result" aria-live="polite"><output id="big"></output> <span id="said"></span></p>
<div id="strip" role="img" aria-label=""></div>
<table id="lines"><thead></thead><tbody></tbody></table>
<p id="note" hidden></p>
{fine}
</section>'''
PAY_FINE = f'<p class="fine">An estimate for someone with one job in {YEAR} and only the basic tax credits. Your real pay may differ if you have benefits, a pension at work, or children to claim. <a href="about.html">How we work it out</a>.</p>'
RRSP = '<details class="extra"><summary>Add RRSP savings</summary><label>I put this much in my RRSP each year: $' + '<input type="text" inputmode="decimal" autocomplete="off" id="rrsp" value="0" data-money></label></details>'

def pay_form(code, title):
    return f'''<form id="ask" class="wrap"><h1>{title}</h1>
<p class="say">I earn {dollar("amount", "65,000", "Pay before tax")} {pick("per", [("year", "a year"), ("month", "a month"), ("two", "every 2 weeks"), ("week", "a week"), ("hour", "an hour")], "How often")} <span id="hours-part" hidden>for {field("hours", "40", "Hours a week", False)} hours a week</span> in {province(code)}</p>
{RRSP}</form>'''

def form(title, sentence, more=""): return f'<form id="ask" class="wrap"><h1>{title}</h1>\n<p class="say">{sentence}</p>{more}</form>'

def faq(items): return '<section class="wrap"><h2>Common questions</h2>' + "".join(f"<h3>{q}</h3><p>{a}</p>" for q, a in items) + "</section>"

def tools(now):
    return '<section class="wrap" id="all"><h2>All calculators</h2>' + "".join(f'<h3 class="group t{i}">{g}</h3><ul class="tools t{i}">' + "".join(f'<li><a href="{href(n)}"><b>{t}</b><span>{d}</span></a></li>' for n, t, d in items if n != now) + "</ul>" for i, (g, items) in enumerate(GROUPS)) + "</section>"

def page(name, title, about, top, body, calc=None, index=True):
    nav = "".join(f'<a href="{href(n)}"{" aria-current=page" if n == name else ""}>{t}</a>' for n, t in [("index", "Pay"), ("tax-refund", "Tax refund"), ("rrsp", "RRSP")]) + ('<a href="#all">' if 'id="all"' in body else '<a href="./#all">') + "All calculators</a>"
    url = f"{SITE}/{clean(name)}"
    data = {"@context": "https://schema.org", "@type": "WebApplication", "name": title, "url": url, "description": about, "applicationCategory": "FinanceApplication", "operatingSystem": "Any", "offers": {"@type": "Offer", "price": "0", "priceCurrency": "CAD"}}
    if not calc: data = {"@context": "https://schema.org", "@type": "Article", "headline": title, "description": about, "url": url, "inLanguage": "en-CA", "author": {"@type": "Person", "name": "Sudeep Bhattarai", "url": "https://sudeepbhattarai.pages.dev/"}}
    if name == "index": data = [data, {"@context": "https://schema.org", "@type": "WebSite", "name": NAME, "url": url}]
    search = f'''<link rel="canonical" href="{url}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{NAME}">
<meta property="og:title" content="{escape(title)}">
<meta property="og:description" content="{escape(about)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{SITE}/share.png">
<meta name="twitter:card" content="summary_large_image">''' + (f'\n<script type="application/ld+json">{json.dumps(data, ensure_ascii=False)}</script>' if calc or name in ("tax-season", "rrsp-or-tfsa", "newcomer-taxes") else "") if index else '<meta name="robots" content="noindex">'
    html = f'''<!doctype html>
<html lang="en-CA">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{CSP}">
<meta name="google-adsense-account" content="ca-pub-5485156668753678">
<title>{escape(title)} | {NAME}</title>
<meta name="description" content="{escape(about)}">
<link rel="icon" href="{ICON}">
<link rel="stylesheet" href="{"/" if name == "404" else ""}style.css">
{search}{VERIFY if name == "index" else ""}
</head>
<body{f' data-calc="{calc}"' if calc else ""}>
<a class="skip" href="#main">Skip to content</a>
<div class="top"><header class="bar"><a class="brand" href="{"/" if name == "404" else "./"}">{COIN}{NAME}</a>{"" if name == "404" else f'<nav aria-label="Calculators">{nav}</nav>'}</header>{top if calc else ""}</div>
<main id="main">
{body}
</main>
<footer><div class="bar"><p>{NAME}. Made in Canada.</p>{"" if name == "404" else '<p><a href="about.html">About and sources</a><a href="privacy.html">Privacy</a></p>'}</div></footer>
{'<script src="rates.js"></script><script src="calc.js"></script>' if calc else ""}
</body>
</html>
'''
    (HERE / f"{name}.html").write_text(html)
    if index: listed.append(url)
    assert not index or (len(title) + len(NAME) + 3 <= 75 and len(about) <= 170), (name, len(title), len(about))

listed = []
answer = lambda fine: ANSWER.format(fine=f'<p class="fine">{fine}</p>' if fine and not fine.startswith("<") else fine)

# ---------- Take-home pay ----------
order = sorted(PROV, key=lambda c: -keep(65000, c))
places = f'''<section class="wrap"><h2>The same pay in every province</h2><p>What you’d keep in a year from <span id="places-pay">$65,000</span>. Choose a place to see its tax rates and common wages.</p>
<ul id="places">''' + "".join(f'<li data-code="{c}"><a href="{slug(c)}.html"><i></i><span>{PROV[c]["name"]}</span><b>{dollars(keep(65000, c))}</b></a></li>' for c in order) + "</ul></section>"
cpp, ei = R["cpp"], R["ei"]
page("index", f"Canada take-home pay calculator {YEAR}", f"See what you keep from your salary or hourly wage in {YEAR} after income tax, CPP and EI, in any province or territory.",
     pay_form("ON", f"Take-home pay in Canada, {YEAR}"),
     answer(PAY_FINE) + tools("index") + places + faq([
         ("What comes off my pay?", "Federal income tax, provincial income tax, the Canada Pension Plan (CPP) and Employment Insurance (EI). In Quebec you pay the Quebec Pension Plan instead of CPP, plus parental insurance. The Northwest Territories and Nunavut also take a 2% payroll tax."),
         (f"What is new for {YEAR}?", f"The main CPP rate falls from 5.95% to {pct(cpp['rate'])}. EI goes from 1.63% to {pct(ei['rate'])} outside Quebec. The federal tax steps move up about 2.6%, so a little more of your pay is taxed at the lower rates."),
         ("Will a raise ever leave me with less?", "Not from the income tax, CPP and EI counted here. A higher tax rate applies only to the part of your pay above that step. Benefits that depend on income, such as the Canada Child Benefit, can shrink as you earn more."),
         ("Why is my first pay of the year smaller?", f"CPP and EI stop once you reach the yearly maximum. If you earn more than about {dollars(round(cpp['top'], -3))}, your pay goes up later in the year when they stop. This calculator spreads them evenly."),
     ]), "pay")

# ---------- Provinces ----------
NOTES = {
    "ON": f"Ontario adds a surtax once your Ontario tax passes {dollars(R['ontario']['surtax'][0][0])}, and a health premium of up to $900 a year. Both are counted here, and so is the reduction for lower incomes.",
    "QC": "Quebec collects its own income tax, so people there pay 16.5% less federal tax. They pay into the Quebec Pension Plan and parental insurance, and a lower EI rate.",
    "BC": f"BC has a tax reduction of up to ${R['bc']['reduction']} for lower incomes, which is counted here. The province has kept its tax steps the same as in 2026.",
    "AB": "Alberta has no provincial sales tax and a large basic amount, so the first part of your pay has no Alberta tax.",
    "MB": "Manitoba’s basic amount shrinks once income passes $200,000 and is gone at $400,000. That is counted here.",
    "NT": "The Northwest Territories take a 2% payroll tax from pay earned there, which is counted here. The territory’s cost of living credit is not.",
    "NU": "Nunavut takes a 2% payroll tax from pay earned there, which is counted here. The territory’s cost of living credit is not.",
    "SK": f"Saskatchewan’s basic amount went up by an extra $500 this year, to {dollars(PROV['SK']['basic'])}.",
    "YT": "Yukon uses the same basic amount and work credit as the federal government.",
    "NS": "Nova Scotia’s HST is 14%, one point lower than in the other Atlantic provinces.",
    "NB": "New Brunswick has four tax steps. Its lower-income tax reduction is not counted here, so people with lower pay may keep a little more.",
    "NL": f"The basic amount went up to {dollars(PROV['NL']['basic'])} this year. The lower-income tax reduction is not counted here, so people with lower pay may keep a little more.",
    "PE": "Prince Edward Island has six tax steps, which did not move this year. Its lower-income tax reduction is not counted here, so people with lower pay may keep a little more.",
}
for c, p in PROV.items():
    n = where(c); N = n[0].upper() + n[1:]
    row = lambda g, first: f"<tr><th scope=row>{first}</th><td>{dollars(g)}</td><td>{dollars(keep(g, c))}</td><td>{dollars(keep(g, c) / 26)}</td></tr>"
    head = lambda first: f"<thead><tr><th scope=col>{first}</th><th scope=col>Year before tax</th><th scope=col>Year after tax</th><th scope=col>Every 2 weeks</th></tr></thead>"
    hourly = "<table>" + head("Hourly") + "<tbody>" + "".join(row(w * 2080, f"${w}") for w in (18, 20, 22, 25, 28, 30, 35, 40, 45, 50, 60)) + "</tbody></table>"
    yearly = "<table>" + head("Salary") + "<tbody>" + "".join(row(g, f"{g // 1000}k") for g in (40000, 50000, 60000, 70000, 80000, 90000, 100000, 120000, 150000, 200000)) + "</tbody></table>"
    s = p["steps"]
    rates = f'<table><thead><tr><th scope=col>Part of your income</th><th scope=col>{escape(p["name"])} rate</th></tr></thead><tbody>' + "".join(f"<tr><th scope=row>{'Up to ' + dollars(s[1][0]) if i == 0 else (dollars(lo) + ' to ' + dollars(s[i + 1][0]) if i + 1 < len(s) else 'Over ' + dollars(lo))}</th><td>{pct(r)}</td></tr>" for i, (lo, r) in enumerate(s)) + "</tbody></table>"
    k25 = keep(52000, c)
    others = '<section class="wrap"><h2>Other places</h2><ul class="links">' + "".join(f'<li><a href="{slug(o)}.html">{PROV[o]["name"]}</a></li>' for o in PROV if o != c) + "</ul></section>"
    page(slug(c), f"{p['name']} take-home pay calculator {YEAR}", f"What you keep from your pay in {n} in {YEAR}. $25 an hour full time is about {dollars(k25)} a year after tax.",
         pay_form(c, f"Take-home pay in {n}, {YEAR}"),
         answer(PAY_FINE) + f'''<section class="wrap"><h2>Hourly wages after tax in {n}</h2><p>For 40 hours a week, paid all 52 weeks.</p>{hourly}</section>
<section class="wrap"><h2>Salaries after tax in {n}</h2>{yearly}</section>
<section class="wrap"><h2>{N} income tax rates, {YEAR}</h2><p>{NOTES[c]}</p>{rates}<p class="fine">You pay no {p["name"]} tax on roughly the first {dollars(p["basic"])}, called the basic personal amount. Federal tax is on top.</p></section>''' + faq([
             (f"How much is $25 an hour after tax in {n}?", f"About {dollars(k25)} a year, or {cents(k25 / 26)} every two weeks, if you work 40 hours a week. That is {cents(k25 / 2080)} for each hour."),
             (f"How much is $60,000 a year after tax in {n}?", f"About {dollars(keep(60000, c))} a year, or {dollars(keep(60000, c) / 12)} a month."),
             (f"What do you keep from $100,000 in {n}?", f"About {dollars(keep(100000, c))} a year, or {dollars(keep(100000, c) / 12)} a month."),
         ]) + others + tools(""), "pay")

# ---------- Tax season ----------
extra = lambda i, label: f'<label>{label} <span class="nb">${field(i, "0", label)}</span></label>'
page("tax-refund", f"Tax refund calculator for {LAST}", f"Estimate your {LAST} Canadian tax refund, or what you’ll owe, before you file in {YEAR}. For every province and territory.",
     form(f"Tax refund estimate for {LAST}", f'In {LAST} I was paid {dollar("amount", "65,000", "Pay before tax, box 14 of your T4")} in {province()} and {dollar("held", "10,000", "Income tax taken off, box 22 of your T4")} was taken for income tax',
          '<details class="extra" open><summary>Add deductions, credits and other income</summary><div class="fields">' + extra("rrsp", "RRSP contributions") + extra("fhsa", "First Home Savings Account (FHSA)") + extra("care", "Child care costs") + extra("dues", "Union or professional dues") + extra("donations", "Donations to charity") + extra("medical", "Medical and dental costs you paid") + extra("tuition", "Tuition fees (lowers tax only)") + extra("side", "Profit from self-employment") + "</div></details>"),
     answer('An estimate for one person. Look at your T4 slip: your pay is in box 14 and the tax taken off is in box 22. Add the slips together if you had more than one job. In Quebec, add box E of your RL-1 to box 22. <a href="about.html">What this leaves out</a>.') + faq([
         ("Why do people get a refund?", "Your employer takes tax off every pay by guessing your tax for the year. If they took too much, you get the extra back. Contributions to an RRSP, child care and donations are the usual reasons, because your employer doesn’t know about them."),
         ("Which amounts can I claim?", "RRSP and FHSA contributions up to your limit, and child care up to $8,000 for a child under 7 or $5,000 for one aged 7 to 16. In a couple, the parent who earns less usually has to claim child care. Medical costs count only above 3% of your income or " + dollars(ALL["medical"]) + ", whichever is less."),
         ("When will I get my refund?", "Usually within about two weeks if you file online and use direct deposit. Paper returns take much longer."),
         ("What if I owe money?", f"Pay by April 30, {YEAR}. If you can’t pay it all, file on time anyway. That avoids the late-filing penalty, and you can ask the CRA for a payment plan."),
         ("Do I get a refund for tuition?", "Not for the tuition itself. It is a non-refundable credit, so it can lower your tax to zero but is never paid out as cash. You only get back income tax that was already taken from your pay. If you had no tax taken, tuition gives you no refund."),
         ("What happens to tuition I can’t use?", "You must use it on your own tax first. After that you can save the rest for a later year, or pass up to $5,000 of this year’s fees, minus what you used, to a parent, grandparent or spouse. File Schedule 11 with your return even if you owe nothing, so the CRA has it on record. This calculator counts the federal credit only. Some provinces add their own."),
         ("Is there any money back for courses?", "There is one: the Canada Training Credit, for workers aged 26 to 65. It can cover half your course fees, up to your own limit, which grows by $250 a year if you qualify. It is not included here. Your limit is on your last notice of assessment."),
     ]) + tools("tax-refund"), "refund")

page("rrsp", f"RRSP tax savings calculator for {LAST}", f"See how much tax an RRSP contribution saves you for {LAST}. The deadline is March 1, {YEAR}.",
     form(f"RRSP tax savings for {LAST}", f'I earned {dollar("amount", "65,000", "Pay before tax")} in {province()} and I’ll put {dollar("rrsp", "5,000", "RRSP contribution")} in my RRSP'),
     answer(f"Contributions made by March 1, {YEAR} can count for {LAST}. You pay tax later, when you take the money out.") + faq([
         ("How much can I put in?", f"18% of what you earned the year before, up to {dollars(ALL['rrsp'][str(LAST)])} for {LAST} and {dollars(ALL['rrsp'][str(YEAR)])} for {YEAR}. Room you didn’t use in past years is added. A workplace pension lowers it. Your exact limit is on your last notice of assessment and in CRA My Account."),
         ("RRSP or TFSA?", "An RRSP helps most if you earn more now than you expect to in retirement. With a TFSA you get no tax break today, but you never pay tax on what you take out. <a href=\"rrsp-or-tfsa.html\">Compare them with examples</a>."),
         ("Should I borrow to contribute?", "Only if you can pay the loan back quickly, for example with the refund. Otherwise the interest can eat up the tax you saved."),
     ]) + tools("rrsp"), "rrsp")

page("self-employed", "Self-employed and gig work tax calculator", "How much tax and CPP to set aside from freelance, delivery, rideshare or other self-employed work in Canada.",
     form("Tax on self-employed and gig work", f'In {pick("year", [(LAST, LAST), (YEAR, YEAR)], "Year", LAST)} I made {dollar("amount", "20,000", "Profit after expenses")} profit working for myself in {province()}, plus {dollar("job", "0", "Pay from a job")} from a job'),
     answer("Profit means what customers paid you, minus your business expenses. GST/HST you collect is separate and isn’t yours to keep.") + faq([
         ("Why is CPP so high?", "In a regular job, your employer pays half. When you work for yourself you pay both halves. You can take the employer half off your income, which is counted here."),
         ("Which expenses can I take off?", "Costs you had to pay to earn the money, such as supplies, phone, software, advertising and the business share of your car. Keep the receipts for six years."),
         ("When do I file and pay?", f"You have until June 15, {YEAR} to file for {LAST}, but any tax you owe is due April 30, {YEAR}."),
         ("Do I have to charge GST/HST?", "Usually once your sales pass $30,000 over four calendar quarters in a row, or in a single quarter. Rideshare and taxi drivers have to register from the first dollar."),
         ("Is EI included?", "No. Self-employed people don’t pay EI unless they sign up for its special benefits."),
     ]) + tools("self-employed"), "self")

DATES = [("January 20", "The first Canada Child Benefit payment of the year."),
         ("Late February", f"Online filing usually opens. Check the CRA’s website for the exact day in {YEAR}."),
         ("March 1", f"Last day for RRSP contributions that count for {LAST}. Employers also have to send T4 slips by now."),
         ("April 30", f"Last day to file your {LAST} return and pay what you owe."),
         ("June 15", "Last day to file if you or your spouse are self-employed. Tax you owe was still due April 30."),
         ("July", "Child benefit and grocery benefit amounts change, based on the return you just filed.")]
page("tax-season", f"Tax season {YEAR}: dates, checklist and free help", f"Everything you need to file your {LAST} Canadian tax return: deadlines, what to gather, what to claim and where to file free.", "", f'''<div class="wrap prose"><h1>Tax season {YEAR}</h1>
<p>What you need to file your {LAST} tax return in Canada. Start with the <a href="tax-refund.html">refund calculator</a> to see roughly where you stand.</p>
<h2>Dates in {YEAR}</h2><ul class="dates">{"".join(f"<li><b>{d}</b><span>{t}</span></li>" for d, t in DATES)}</ul>
<h2>What to gather</h2>
<ul><li><b>From work:</b> a T4 from every job. In Quebec, also an RL-1.</li>
<li><b>From the government:</b> a T4E if you got EI, and slips for CPP or Old Age Security.</li>
<li><b>From your bank:</b> T5 or T3 slips for interest and investments, and RRSP and FHSA receipts.</li>
<li><b>From school:</b> a T2202 for tuition, and interest paid on government student loans.</li>
<li><b>Receipts:</b> child care, medical and dental, donations, union dues, and moving costs if you moved at least 40 km for work or school.</li>
<li><b>If you work for yourself:</b> your sales, expenses and car log.</li>
<li><b>Your last notice of assessment.</b> It shows your RRSP limit and amounts carried over.</li></ul>
<p>Most slips also appear in CRA My Account, so check there if one is missing.</p>
<h2>Should I file if I earned little or nothing?</h2>
<p>Yes. The Canada Child Benefit and the Canada Groceries and Essentials Benefit (the old GST/HST credit) are worked out from your return. If you don’t file, the payments can stop. Newcomers should file for their first year too.</p>
<p>New here? Read <a href="newcomer-taxes.html">your first tax return in Canada</a>.</p>
<h2>Ways to file for free</h2>
<ul><li><b>Free tax software.</b> The CRA keeps a list of approved programs, and several are free for everyone.</li>
<li><b><a href="https://www.canada.ca/en/revenue-agency/services/tax/individuals/community-volunteer-income-tax-program.html">Free tax clinics</a>.</b> Volunteers do your return if your income is modest and your taxes are simple. The suggested limit is $40,000 for one person and $65,000 for a family of four. They don’t do self-employed returns.</li></ul>
<h2>If you’re late</h2>
<p>If you owe tax and file late, the penalty is 5% of what you owe, plus 1% for each full month, up to 12 months. Interest is added every day. If you’re getting a refund there is no penalty, but you wait longer for your money.</p>
<h2>Watch out for scams</h2>
<p>The CRA doesn’t send refunds by text message or e-transfer, and never asks for gift cards or cryptocurrency. If a message worries you, don’t press the link. Sign in to CRA My Account yourself and look there.</p></div>''' + tools("tax-season"))

# ---------- Guides ----------
def saved(pay_, put):  # Ontario tax saved this year by an RRSP contribution
    f = lambda g, off: tax_only(g, off)
    return f(pay_, 0) - f(pay_, put)

def tax_only(gross, off):
    c = R["cpp"]; counted = max(0, min(gross, c["top"]) - c["free"]); second = max(0, min(gross, c["top2"]) - c["top"]) * c["rate2"]; ei = min(gross, R["ei"]["top"]) * R["ei"]["rate"]
    f, p, o = R["fed"], PROV["ON"], R["ontario"]; income = gross - counted * c["extra"] - second - off; credits = counted * c["base"] + ei
    fed = max(0, steps(f["steps"], income) - f["steps"][0][1] * (fed_basic(income) + credits + f["work"]))
    loc = max(0, steps(p["steps"], income) - p["steps"][0][1] * (p["basic"] + credits)); loc += sum(max(0, loc - t) * r for t, r in o["surtax"]); loc -= clamp(2 * o["reduction"] - loc, 0, loc)
    b = [b for b in o["health"] if income > b[0]]
    return fed + loc + (min(b[-1][2], b[-1][1] + (income - b[-1][0]) * b[-1][3]) if b else 0)

rows = "".join(f"<tr><th scope=row>{dollars(g)}</th><td>{dollars(saved(g, 5000))}</td><td>{dollars(5000 - round(saved(g, 5000)))}</td></tr>" for g in (35000, 50000, 65000, 85000, 120000))
tl = ALL["tfsa"][str(YEAR)]
page("rrsp-or-tfsa", f"RRSP or TFSA: which should you use first in {YEAR}?", "A plain guide to choosing between an RRSP and a TFSA in Canada, with the tax saved at different incomes.", "", f'''<div class="wrap prose"><h1>RRSP or TFSA: which first?</h1>
<p><b>Short answer:</b> if you earn under about $55,000, a TFSA is usually the better first choice. If you earn well above that, an RRSP often wins. If your employer matches RRSP contributions, take the match first at any income.</p>
<h2>The difference</h2>
<ul><li><b>RRSP:</b> you pay less tax now, and pay tax when you take the money out. It works best if your tax rate is lower when you retire.</li>
<li><b>TFSA:</b> you get nothing off your tax now, but growth and withdrawals are never taxed. You can take money out any time, and the room comes back the next January.</li></ul>
<h2>What a $5,000 RRSP contribution saves</h2>
<table><thead><tr><th scope=col>Your pay</th><th scope=col>Tax saved</th><th scope=col>Real cost to you</th></tr></thead><tbody>{rows}</tbody></table>
<p class="fine">For one person in Ontario in {YEAR} with only the basic credits. <a href="rrsp.html">Try your own pay and province</a>.</p>
<h2>Pick a TFSA first if</h2>
<ul><li>you expect to earn more later, so the RRSP room will be worth more then;</li><li>you might need the money in the next few years;</li><li>you expect a low income in retirement. RRSP withdrawals count as income and can shrink benefits such as the Guaranteed Income Supplement. TFSA withdrawals don’t.</li></ul>
<h2>Pick an RRSP first if</h2>
<ul><li>your employer adds money when you do;</li><li>you earn much more now than you will in retirement;</li><li>you get the Canada Child Benefit. A contribution lowers your family income, so the <a href="child-benefit.html">benefit goes up</a> too.</li></ul>
<h2>Buying your first home?</h2>
<p>Look at the First Home Savings Account (FHSA) before either one. Money going in lowers your tax like an RRSP, and money coming out for a first home is tax free like a TFSA. You can add up to $8,000 a year and $40,000 in total.</p>
<h2>Limits for {YEAR}</h2>
<ul><li><b>TFSA:</b> {dollars(tl)}, plus any room you haven’t used. <a href="tfsa.html">Work out your TFSA room</a>.</li>
<li><b>RRSP:</b> 18% of what you earned in {LAST}, up to {dollars(ALL["rrsp"][str(YEAR)])}, plus unused room. Contributions made by March 1, {YEAR} can count for {LAST}.</li></ul>
<p>This is general information, not advice about your own situation.</p></div>''' + tools("rrsp-or-tfsa"))

page("newcomer-taxes", f"First tax return in Canada: a guide for newcomers ({YEAR})", f"How newcomers, international students and workers file a first Canadian tax return for {LAST}: what you need, what to report and which benefits it unlocks.", "", f'''<div class="wrap prose"><h1>Your first tax return in Canada</h1>
<p>If you moved to Canada in {LAST}, you’ll usually file your first return by April 30, {YEAR}. This guide covers the basics for new permanent residents, students, workers and refugees.</p>
<h2>Do I have to file?</h2>
<p>You must file if you owe tax. File even if you earned nothing, because benefits such as the Canada Child Benefit depend on it, and it starts your tax record. If too much tax came off your pay, filing is also how you get it back.</p>
<h2>What counts as becoming a resident?</h2>
<p>For tax, it depends on your ties to Canada, not your immigration status. For many newcomers it starts the day they arrive to live here. Students and temporary workers can be residents for tax too.</p>
<h2>What you need</h2>
<ul><li>your Social Insurance Number (SIN), or a temporary tax number from the CRA if you can’t get a SIN;</li><li>the date you arrived;</li><li>slips such as a T4 from work and a T2202 from school;</li><li>what you earned outside Canada in {LAST} before you arrived, in Canadian dollars;</li><li>your bank details, for direct deposit.</li></ul>
<h2>What do I report?</h2>
<p>Income from anywhere in the world from the day you became a resident, and only Canadian income from before that day. Your basic tax-free amount is often smaller in the first year, because it is partly based on the number of days you lived here. <b>Our <a href="tax-refund.html">refund calculator</a> assumes a full year in Canada</b>, so your first refund may be lower than it shows.</p>
<h2>Benefits to apply for</h2>
<p>You don’t have to wait for tax season for these.</p>
<ul><li><b><a href="child-benefit.html">Canada Child Benefit</a>:</b> if you have children under 18. Temporary residents usually qualify after 18 months in Canada.</li>
<li><b>Canada Groceries and Essentials Benefit,</b> the old GST/HST credit. In your first year you apply with form RC151, unless you’re applying for the Canada Child Benefit, which covers both.</li>
<li><b>Provincial benefits:</b> many are paid automatically once you’ve filed.</li></ul>
<h2>Students</h2>
<p>Report your tuition even if you owe no tax. It lowers tax but is never paid out as cash. You can save the unused part for a year when you do, or pass some of it to a parent or spouse. Rent and groceries aren’t claimed on the federal return, though some provinces have credits for rent.</p>
<h2>Saving in your first year</h2>
<p>Your TFSA room starts the year you become a resident, if you’re 18 or older. <a href="tfsa.html">See how much you have</a>. RRSP room comes from Canadian income, so it usually starts the year after your first return.</p>
<h2>Where to get free help</h2>
<p><a href="https://www.canada.ca/en/revenue-agency/services/tax/individuals/community-volunteer-income-tax-program.html">Free tax clinics</a> help people with a modest income and simple taxes, and many are run by settlement agencies and universities. You need a SIN to file online. Paper returns take longer, about 8 to 12 weeks. The CRA has more on its page for <a href="https://www.canada.ca/en/revenue-agency/services/tax/international-non-residents/individuals-leaving-entering-canada-non-residents/newcomers-canada-immigrants.html">newcomers to Canada</a>.</p></div>''' + tools("newcomer-taxes"))

# ---------- Benefits, saving and debt ----------
kids = ALL["ccb"]
page("child-benefit", "Canada Child Benefit calculator", f"Work out your monthly Canada Child Benefit payment for July {LAST} to June {YEAR}.",
     form(f"Canada Child Benefit, July {LAST} to June {YEAR}", f'We have {field("young", "1", "Children under 6", False)} under 6 and {field("old", "1", "Children aged 6 to 17", False)} aged 6 to 17, and our family income was {dollar("amount", "90,000", "Family income")}'),
     answer(f"Use your family’s {LAST - 1} net income: line 23600 of your return plus your spouse’s. With shared custody you usually get half. Extra money for a child with a disability, and provincial benefits, are not included.") + faq([
         ("What is the most I can get?", f"{dollars(kids['young'])} a year for each child under 6 and {dollars(kids['old'])} for each child aged 6 to 17. Families with income under {dollars(kids['from'])} get the full amount."),
         ("How do I get it?", "Many parents apply when they register the birth. Otherwise apply in CRA My Account. After that, both parents have to file a tax return every year, even with no income."),
         (f"When is it paid in {YEAR}?", "January 20, February 19, March 19, April 20, May 20, June 18, July 20, August 20, September 20, October 20, November 19 and December 13."),
         ("Is it taxed?", "No. You don’t pay tax on it or report it as income."),
     ]) + tools("child-benefit"), "child")

page("ei", f"EI calculator {YEAR}", f"Estimate your weekly Employment Insurance payment in {YEAR} for job loss, maternity or parental leave.",
     form(f"Employment Insurance payments, {YEAR}", f'I usually earn {dollar("amount", "1,100", "Weekly pay before tax")} a week and I need EI for {pick("kind", [("job", "losing my job"), ("baby", "maternity leave"), ("short", "parental leave, up to 12 months"), ("long", "parental leave, up to 18 months")], "Kind of benefit")}'),
     answer("EI looks at your best weeks in the past year, so your real amount may differ. Income tax is taken off EI. In Quebec, maternity and parental benefits come from the province’s own plan (QPIP), which pays different amounts.") + faq([
         ("How long does it last?", "Regular benefits last 14 to 45 weeks, depending on how many hours you worked and the unemployment rate where you live."),
         ("When should I apply?", "As soon as you stop working, even if you’re still waiting for papers from your employer. If you wait more than four weeks after your last day, you may lose benefits. There is usually a one-week wait that isn’t paid."),
         ("Can I get EI if I quit?", "Usually not, unless you had a good reason under the EI rules, such as unsafe work or harassment."),
     ]) + tools("ei"), "ei")

tf = ALL["tfsa"]
page("tfsa", f"TFSA room calculator {YEAR}", f"Work out how much you can put in a TFSA in {YEAR}, including if you moved to Canada.",
     form(f"TFSA room in {YEAR}", f'I was born in {field("born", "1995", "Year you were born", False)} and have lived in Canada since {field("since", "2009", "Year you became a resident of Canada", False)}. So far I’ve put in {dollar("amount", "10,000", "TFSA contributions so far")}'),
     answer("If you were born in Canada, use your birth year for both. If you took money out in past years, take that amount off what you put in. If you took some out this year, that room comes back next January.") + f'''<section class="wrap"><h2>TFSA limit for each year</h2><table><thead><tr><th scope=col>Years</th><th scope=col>Limit each year</th></tr></thead><tbody>{"".join(f"<tr><th scope=row>{y}</th><td>{dollars(v)}</td></tr>" for y, v in (("2009 to 2012", tf["2009"]), ("2013 and 2014", tf["2013"]), ("2015", tf["2015"]), ("2016 to 2018", tf["2016"]), ("2019 to 2022", tf["2019"]), ("2023", tf["2023"]), ("2024 to 2026", tf["2024"]), ("2027", tf["2027"])))}</tbody></table><p class="fine">Someone who was 18 or older and living in Canada in 2009 has had {dollars(sum(tf.values()))} of room in total.</p></section>''' + faq([
         ("I’m new to Canada. When does my room start?", "In the year you become a resident of Canada for tax, if you’re 18 or older. You get that whole year’s limit, but nothing for the years before."),
         ("What happens if I put in too much?", "The CRA charges 1% of the extra amount for every month it stays in the account."),
         ("Where can I see my real room?", "In CRA My Account. It can be out of date early in the year, because banks report last year’s contributions by the end of February."),
     ]) + tools("tfsa"), "tfsa")

page("savings", "Savings growth calculator", "See what regular monthly saving grows into over time.",
     form("Savings growth", f'I start with {dollar("amount", "1,000", "Starting amount")}, add {dollar("monthly", "200", "Added each month")} a month, and earn <span class="nb">{field("rate", "4", "Yearly growth, percent", False)}%</span> for {field("years", "10", "Number of years", False)} years'),
     answer("Assumes the same growth every year, added monthly, with no tax or fees. Real investments go up and down. The rate shown is only an example.") + faq([
         ("What rate should I use?", "For a savings account or GIC, use the rate your bank offers. For investments nobody knows, so try a low number and a higher one."),
         ("How do I avoid tax on the growth?", "Keep the savings in a TFSA. You can check your <a href=\"tfsa.html\">TFSA room here</a>."),
     ]) + tools("savings"), "savings")

page("debt", "Credit card and debt payoff calculator", "See how long a credit card or loan takes to pay off, and how much interest you save by paying more.",
     form("Debt payoff", f'I owe {dollar("amount", "5,000", "What you owe")} at <span class="nb">{field("rate", "20.99", "Interest rate, percent", False)}%</span> and pay {dollar("monthly", "200", "Payment each month")} a month'),
     answer("Assumes you don’t add new spending and the rate stays the same. Interest is added monthly.") + faq([
         ("Which debt should I pay first?", "Pay the minimum on everything, then put any extra money on the debt with the highest rate. That costs the least."),
         ("Can I get a lower rate?", "Often. Ask your bank for a lower-rate card or a line of credit, or look at a balance transfer. Check the fee and what the rate becomes afterwards."),
         ("What if I can’t keep up?", "A non-profit credit counsellor can help you make a plan, usually for free. Be careful with companies that ask for a large fee up front."),
     ]) + tools("debt"), "debt")

# ---------- The rest ----------
page("hourly", f"Hourly wage to salary calculator {YEAR}", "Turn an hourly wage into a yearly salary, and see what is left after tax in any Canadian province.",
     form("Hourly wage to salary", f'I make {dollar("amount", "25", "Hourly wage")} an hour for {field("hours", "40", "Hours a week", False)} hours a week, {field("weeks", "52", "Paid weeks a year", False)} paid weeks a year, in {province()}'),
     answer(PAY_FINE) + faq([
         ("How do I turn an hourly wage into a salary by myself?", "For full-time work, multiply by 2,080, which is 40 hours times 52 weeks. $25 an hour is $52,000 a year. For a quick guess, double the wage and add three zeros: $25 becomes about $50,000."),
         ("What counts as a paid week?", "Every week you get paid for, including paid holidays. If you take two weeks off without pay, use 50."),
         ("Is overtime included?", "No. In most provinces overtime pays one and a half times your wage after a set number of hours, and the rules differ in each place."),
     ]) + tools("hourly"), "hourly")

rate_rows = "".join(f"<tr><th scope=row>{p['name']}</th><td>{' + '.join(f'{r:g}% {t}' for t, r in p['sales'])}</td><td>{sum(r for _, r in p['sales']):g}%</td></tr>" for p in PROV.values())
page("sales-tax", "GST, HST and PST calculator", "Add sales tax to a price or take it back out, for every Canadian province and territory.",
     form("Sales tax in Canada", f'{dollar("amount", "100", "Price")} {pick("way", [("add", "before tax"), ("out", "with tax included")], "Is tax included?")} in {province()}'),
     answer("Some things are taxed less or not at all, such as basic groceries and prescription drugs.") + f'<section class="wrap"><h2>Sales tax by province</h2><table><thead><tr><th scope=col>Place</th><th scope=col>Taxes</th><th scope=col>Total</th></tr></thead><tbody>{rate_rows}</tbody></table></section>' + faq([
         ("How do I take the tax out of a price?", "Divide by one plus the rate. In Ontario, $113 divided by 1.13 is $100. Taking 13% off $113 gives the wrong answer."),
         ("What is the difference between GST and HST?", "GST is the 5% federal tax. HST combines the federal tax with a provincial one into a single tax. Some provinces charge their own separate tax beside GST: PST, called RST in Manitoba and QST in Quebec."),
         ("Which province’s tax do I pay when I shop online?", "Usually the one where the item is delivered."),
     ]) + tools("sales-tax"), "sales")

page("mortgage", "Canadian mortgage payment calculator", "Work out a mortgage payment the Canadian way, with mortgage insurance and total interest.",
     form("Mortgage payment", f'A {dollar("amount", "600,000", "Home price")} home with {dollar("down", "60,000", "Down payment")} down at <span class="nb">{field("rate", "4.5", "Interest rate, percent", False)}%</span> over {pick("years", YEARS((5, 10, 15, 20, 25, 30)), "Length of the mortgage", 25)}, paid {pick("often", [("month", "monthly"), ("two", "every 2 weeks"), ("fast", "every 2 weeks, faster")], "How often you pay")}'),
     answer("For fixed-rate mortgages, with the rate staying the same the whole time. Property tax, heating, condo fees and closing costs are extra. The rate shown is only an example.") + faq([
         ("What is the smallest down payment in Canada?", "5% of the first $500,000 and 10% of the part from $500,000 to $1.5 million. At $1.5 million or more it is 20% of the whole price."),
         ("What is mortgage insurance?", "It protects the lender, not you, and is needed when you put less than 20% down. It costs 2.8% to 4% of the loan, and 0.2 points more for a 30-year mortgage. It is usually added to the loan, as it is here. Some provinces charge sales tax on it, which you pay up front."),
         ("What does “every 2 weeks, faster” mean?", "Banks call it accelerated biweekly. You pay half the monthly amount every two weeks. That makes 26 half payments, the same as 13 monthly payments a year, so you finish sooner and pay less interest."),
         ("Why doesn’t this match an American calculator?", "Canadian fixed-rate mortgages add interest twice a year. American ones add it every month, which makes the payment slightly higher."),
     ]) + tools("mortgage"), "mortgage")

page("car-loan", "Canadian car loan calculator", "Work out a monthly car payment in Canada with sales tax, down payment and interest included.",
     form("Car loan payment", f'A {dollar("amount", "35,000", "Car price")} car in {province()} with {dollar("down", "5,000", "Down payment")} down at <span class="nb">{field("rate", "7", "Interest rate, percent", False)}%</span> over {pick("years", YEARS(range(1, 9)), "Length of the loan", 5)}'),
     answer("Uses the regular sales tax for a car from a dealer. Private sales, expensive cars and trade-ins are often taxed differently. Dealer fees and registration are extra. The rate shown is only an example.") + faq([
         ("Is a longer loan cheaper?", "Each payment is smaller, but you pay more in total because interest runs for longer. Try 5 years and then 8 to see the difference."),
         ("Do I pay sales tax on a used car?", "From a dealer, yes. In a private sale there is usually no GST, but most provinces charge their own tax when you register the car."),
         ("What should I ask the dealer?", "Ask for the total cost with all fees and interest, not only the payment. A low payment can hide a long loan."),
     ]) + tools("car-loan"), "car")

person = lambda i, v: f'<li><label for="pay{i}">Person {i} earns</label> $<input type="text" inputmode="decimal" autocomplete="off" id="pay{i}" value="{v}" data-money></li>'
page("rent-split", "Fair rent split calculator", "Split rent or bills fairly by what each person earns, for couples and roommates.",
     form("Split the rent fairly", f'We share {dollar("amount", "2,400", "Rent or bills to share")} a month', f'<ul id="people">{person(1, "70,000")}{person(2, "45,000")}</ul><button class="btn" type="button" id="add">Add a person</button><button class="btn" type="button" id="less">Remove one</button>'),
     answer("Use yearly or monthly pay, as long as everyone uses the same one.") + faq([
         ("How does splitting by income work?", "Everyone pays the same percentage of their own pay. If you earn 60% of the money coming in, you pay 60% of the rent."),
         ("Should we use pay before or after tax?", "After tax is a little fairer, because people who earn more pay a bigger share of it in tax. You can find each person’s number with the <a href=\"./\">take-home pay calculator</a>."),
         ("What if one bedroom is bigger?", "Agree on an amount for the bigger room first, take it off the total, and split the rest here."),
     ]) + tools("rent-split"), "rent")

page("tip", "Tip calculator and bill splitter", "Work out the tip and what each person pays.",
     form("Tip and split the bill", f'The bill is {dollar("amount", "84.50", "Bill")} and we tip <span class="nb">{field("rate", "18", "Tip, percent", False)}%</span> split {field("ways", "2", "Number of people", False)} ways'),
     answer("Each share is rounded up to the next cent.") + faq([
         ("How much do people tip in Canada?", "At sit-down restaurants, 15% to 20% is common. For takeout it is up to you."),
         ("Should I tip on the amount before tax?", "Either is fine. Card machines usually work the tip out on the total with tax, so tipping the same percentage on the amount before tax costs a little less."),
     ]) + tools("tip"), "tip")

page("about", "About and sources", "Who made Loonie Math, where the numbers come from and what they leave out.", "", f'''<div class="wrap prose"><h1>About and sources</h1>
<p>{NAME} answers everyday money questions for people in Canada. It was made by Sudeep Bhattarai, an IT support specialist in Waterloo, Ontario. <a href="https://sudeepbhattarai.pages.dev/">See Sudeep’s portfolio</a>.</p>
<p>These are estimates to help you plan. They are not tax or financial advice. For a decision that matters, check with the Canada Revenue Agency, your payroll department or your lender.</p>
<h2>Report a problem or ask a question</h2>
<p>If a number looks wrong, write on the <a href="https://github.com/Sudee470/loonie-math/issues">project page</a>. Say which calculator you used and what you typed. Anyone can read what you post there, so leave out personal details.</p>
<h2>Where the numbers come from</h2>
<ul><li><b>Income tax, CPP, EI and Quebec’s pension and parental insurance:</b> <a href="https://www.canada.ca/en/revenue-agency/services/forms-publications/payroll/t4127-payroll-deductions-formulas.html">the Canada Revenue Agency’s payroll formulas</a>, 124th edition, for January 1, {YEAR}. The agency says some of the changes still have to be passed into law.</li>
<li><b>Quebec income tax:</b> <a href="https://cdn-contenu.quebec.ca/cdn-contenu/adm/min/finances/publications-adm/parametres/AUTEN_IncomeTax2027.pdf">Quebec’s Ministry of Finance</a>.</li>
<li><b>Tax for {LAST}:</b> the same formulas, checked against <a href="https://www.taxtips.ca/">TaxTips.ca</a>. Provincial donation rates come from <a href="https://provincecompare.ca/charitable-donation-tax-credit-by-province">ProvinceCompare</a>, because the {LAST} forms aren’t all published yet.</li>
<li><b>RRSP and TFSA limits:</b> <a href="https://www.canada.ca/en/revenue-agency/services/tax/registered-plans-administrators/pspa/mp-rrsp-dpsp-tfsa-limits-ympe.html">the Canada Revenue Agency</a>.</li>
<li><b>Child benefit:</b> <a href="https://www.canada.ca/en/revenue-agency/services/child-family-benefits/canada-child-benefit/how-much.html">the Canada Revenue Agency</a>. <b>EI:</b> <a href="https://www.canada.ca/en/services/benefits/ei/ei-regular-benefit/benefit-amount.html">Service Canada</a>.</li>
<li><b>Sales tax:</b> <a href="https://www.canada.ca/en/revenue-agency/services/tax/businesses/topics/gst-hst-businesses/charge-collect-which-rate/calculator.html">the Canada Revenue Agency</a>.</li>
<li><b>Down payments and mortgage insurance:</b> <a href="https://www.canada.ca/en/financial-consumer-agency/services/mortgages/down-payment.html">the Financial Consumer Agency of Canada</a> and <a href="https://www.cmhc-schl.gc.ca/consumers/home-buying/mortgage-loan-insurance-for-consumers/cmhc-mortgage-loan-insurance-cost">CMHC</a>.</li></ul>
<p>Rates last checked on {ALL["checked"]}.</p>
<h2>What the pay and tax calculators leave out</h2>
<ul><li>Credits we don’t ask about, such as those for a spouse, age, disability or living in the north, and refundable benefits such as the Canada Workers Benefit.</li>
<li>Lower-income tax reductions in New Brunswick, Newfoundland and Labrador, and Prince Edward Island.</li>
<li>Workplace pensions, union dues, health plans and other things your employer takes off.</li>
<li>Investments, rental income and capital gains.</li>
<li>Small provincial differences in medical and tuition credits, and Quebec’s health contribution on self-employed income.</li></ul></div>''')

page("privacy", "Privacy", "What Loonie Math does with your information: the numbers you type stay on your device.", "", f'''<div class="wrap prose"><h1>Privacy</h1>
<p>The numbers you type stay on your device. The sums are done in your browser, and nothing you enter is sent to us or saved.</p>
<h2>Accounts</h2><p>There are no accounts, and nothing to sign up for.</p>
<h2>Ads and cookies</h2>
<p>{NAME} is free, and plans to show ads from Google AdSense to help pay for it. There are no ads yet, and today the site sets no cookies and has no analytics.</p>
<p>When ads start, this is how they work:</p>
<ul><li>Google and other advertising companies use cookies to show ads based on your visits to this website and others.</li>
<li>To show and measure ads, they receive details such as your IP address, browser type and the page you are on.</li>
<li>You can turn off personalised ads from Google in <a href="https://adssettings.google.com/">Google’s ad settings</a>, and from many other companies at <a href="https://optout.aboutads.info/">aboutads.info</a>.</li></ul>
<p>Google explains more in <a href="https://policies.google.com/technologies/partner-sites">how it uses information from sites that use its services</a>. We never give advertisers the numbers you type.</p>
<h2>Links</h2><p>Links to other websites follow those websites’ own privacy rules.</p></div>''')
page("404", "Page not found", "This page doesn’t exist.", "", '<div class="wrap prose"><h1>Page not found</h1><p>This address doesn’t lead anywhere. <a href="/">Go to the calculators</a>.</p></div>', index=False)

(HERE / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(f"<url><loc>{u}</loc></url>\n" for u in listed) + "</urlset>\n")
(HERE / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n")
print(len(listed), "pages")
