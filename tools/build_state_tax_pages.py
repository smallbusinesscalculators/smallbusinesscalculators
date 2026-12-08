#!/usr/bin/env python3
"""Build the 51 state sales tax calculator pages and the /sales-tax-by-state.html hub
from data/state-sales-tax.json. Run from the repo root:  python3 tools/build_state_tax_pages.py

To change a rate: edit data/state-sales-tax.json (state_rate / mandatory_local_addon / statewide_rate,
avg_local_rate, avg_combined_rate), update "verified" and "rates_as_of", then rerun this script.
"""
import datetime
import html
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE = "https://smallbusinesscalculators.com/"
data = json.loads((ROOT / "data" / "state-sales-tax.json").read_text())
STATES = data["states"]
SRC = data["sources"]
VERIFIED = datetime.date.fromisoformat(data["verified"])
AS_OF = datetime.date.fromisoformat(data["rates_as_of"])


def human(d):
    return f"{d.strftime('%B')} {d.day}, {d.year}"


def pct(x):
    s = f"{x:.3f}".rstrip("0").rstrip(".")
    if "." not in s:
        s += ".0"
    return s + "%"


template = (ROOT / "sales-tax-calculator.html").read_text()
NAV = template[template.index("<body>"):template.index('<div class="wrap">')]
FOOTER = template[template.index('<footer class="sbc-footer">'):template.index("</footer>") + len("</footer>")]

ranked = sorted([s for s in STATES if s["statewide_rate"] > 0], key=lambda s: -s["statewide_rate"])


def rank_of(s):
    if s["statewide_rate"] == 0:
        return None
    return 1 + sum(1 for o in ranked if o["statewide_rate"] > s["statewide_rate"])


def notes_for(s):
    n = s["name"]
    out = []
    if s["mandatory_local_addon"]:
        out.append(f"{poss(n)} {pct(s['statewide_rate'])} includes a mandatory {pct(s['mandatory_local_addon'])} local add-on that applies everywhere in the state "
                   f"(the state-level rate itself is {pct(s['state_rate'])}).")
    if n == "New Jersey":
        out.append("New Jersey has no general local sales taxes, except Salem County, which is not subject to the statewide rate and charges a lower rate instead.")
    if n == "Hawaii":
        out.append("Hawaii's tax is a general excise tax (GET) charged to the business rather than a sales tax on the buyer. "
                   "Businesses may pass it on to customers, so the amount on a receipt can be slightly higher than the rate shown here.")
    if n == "Alaska":
        out.append("Alaska has no statewide sales tax, but many cities and boroughs charge a local sales tax.")
    elif s["statewide_rate"] == 0:
        out.append(f"{n} has no statewide sales tax and no general local sales taxes.")
    for ch in s.get("schedule", []):
        d = datetime.date.fromisoformat(ch["effective"])
        out.append(f"The rate is scheduled to change to {pct(ch['statewide_rate'])} on {human(d)}"
                   + (f" ({ch['why']})" if ch.get('why') else "") + ". This calculator switches automatically on that date.")
    if s["avg_local_rate"] > 0 and n != "Alaska":
        out.append(f"Cities, counties and special districts in {n} add local sales tax on top of the statewide rate, "
                   f"so the rate at a specific address is often higher.")
    return out


def poss(n):
    return n + ("'" if n.endswith("s") else "'s")


def page(s):
    n, url = s["name"], BASE + s["slug"]
    rate, local, comb = s["statewide_rate"], s["avg_local_rate"], s["avg_combined_rate"]
    if local < 0:
        comb = rate  # e.g. New Jersey: only Salem County is below; explained in the notes
    r = rank_of(s)
    no_tax = rate == 0
    title = f"{n} Sales Tax Calculator ({VERIFIED.year}): {pct(rate)} Statewide Rate" if not no_tax else f"{n} Sales Tax Calculator ({VERIFIED.year}): No Statewide Sales Tax"
    desc = (f"Free {n} sales tax calculator. Add {poss(n)} {pct(rate)} statewide rate plus your local rate to any price, or remove tax from a total. Rates verified {human(VERIFIED)}."
            if not no_tax else f"{n} has no statewide sales tax. Use this calculator to add any local sales tax to a price, or remove tax from a total. Verified {human(VERIFIED)}.")
    lead = (f"{poss(n)} statewide sales tax rate is <strong>{pct(rate)}</strong>. Local taxes add an average of <strong>{pct(max(local, 0))}</strong>, "
            f"for an average combined rate of <strong>{pct(comb)}</strong>." if not no_tax else
            f"{n} has <strong>no statewide sales tax</strong>." + (f" Local taxes average <strong>{pct(local)}</strong>." if local > 0 else ""))
    ex_amt = 100.0
    ex_local = max(local, 0)
    from decimal import Decimal, ROUND_HALF_UP
    ex_tax = float((Decimal(str(ex_amt)) * (Decimal(str(rate)) + Decimal(str(ex_local))) / 100).quantize(Decimal("0.01"), ROUND_HALF_UP))
    notes = "\n".join(f"            <li>{html.escape(x)}</li>" for x in notes_for(s))
    rank_line = (f"<p>{n} has the <strong>#{r}</strong> highest statewide rate of the 45 states plus DC that charge one.</p>" if r else "")
    faqs = [
        (f"What is the sales tax rate in {n}?",
         (f"The statewide sales tax rate in {n} is {pct(rate)}. Local sales taxes average {pct(ex_local)}, so the average combined rate is {pct(comb)}. "
          + (f"The exact rate depends on the city and county." if local > 0 else f"{n} has no general local sales taxes.") if not no_tax else
          f"{n} has no statewide sales tax." + (f" Local sales taxes average {pct(local)}." if local > 0 else ""))),
        (f"How do I calculate sales tax in {n}?",
         f"Multiply the price by the combined rate (statewide {pct(rate)} plus your local rate) and divide by 100. "
         f"For a $100 item at {pct(rate + ex_local)}, the tax is ${ex_tax:,.2f} and the total is ${ex_amt + ex_tax:,.2f}."),
        (f"How do I find my local sales tax rate in {n}?",
         f"Look up the address on the {n} tax agency's website. The Federation of Tax Administrators lists every state's tax agency."),
        ("How do I remove sales tax from a total?",
         "Divide the total by 1 plus the combined rate. For example, $107.00 at 7% is $107.00 ÷ 1.07 = $100.00 before tax. Switch the calculator to 'Remove tax from a total'."),
    ]
    faq_html = "\n".join(f'''          <div class="faq-item">
            <h3>{html.escape(q)}</h3>
            <p>{html.escape(a)}</p>
          </div>''' for q, a in faqs)
    schema = [
        {"@context": "https://schema.org", "@type": "WebApplication", "name": f"{n} Sales Tax Calculator", "url": url,
         "applicationCategory": "BusinessApplication", "operatingSystem": "Any",
         "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"}},
        {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faqs]},
        {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": BASE},
            {"@type": "ListItem", "position": 2, "name": "Sales Tax by State", "item": BASE + "sales-tax-by-state.html"},
            {"@type": "ListItem", "position": 3, "name": f"{n} Sales Tax Calculator", "item": url}]},
    ]
    schema_html = "\n".join(f'  <script type="application/ld+json">\n{json.dumps(x, indent=2, ensure_ascii=False)}\n  </script>' for x in schema)
    sched = json.dumps([{"from": c["effective"], "rate": c["statewide_rate"]} for c in s.get("schedule", [])])
    return f'''<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />

  <title>{html.escape(title)}</title>
  <meta name="description" content="{html.escape(desc)}" />
  <meta name="robots" content="index,follow" />
  <link rel="canonical" href="{url}" />
  <link rel="icon" href="/favicon.svg" type="image/svg+xml" />
  <link rel="icon" href="/favicon.ico" sizes="any" />

  <meta property="og:type" content="website" />
  <meta property="og:title" content="{html.escape(title)}" />
  <meta property="og:description" content="{html.escape(desc)}" />
  <meta property="og:url" content="{url}" />
  <meta property="og:image" content="{BASE}og.png" />
  <meta name="twitter:card" content="summary_large_image" />

  <link rel="stylesheet" href="styles.css" />
  <style>
    .field-hint {{ font-size: 13px; color: var(--muted); margin-top: 6px; margin-bottom: 14px; }}
    .mode-row {{ display: flex; gap: 16px; flex-wrap: wrap; margin-bottom: 14px; }}
    .mode-row label {{ font-weight: 600; display: inline-flex; gap: 8px; align-items: center; }}
    .mode-row input[type=radio] {{ width: auto; margin: 0; padding: 0; box-shadow: none; }}
    .verified {{ font-size: 14px; color: var(--muted); }}
  </style>
{schema_html}
</head>

{NAV}<div class="wrap">
    <div class="calc-wrap">

      <a href="/sales-tax-by-state.html" class="back-link">← Sales tax by state</a>

      <nav class="breadcrumb" aria-label="Breadcrumb">
        <a href="/">Home</a> › <a href="/sales-tax-by-state.html">Sales Tax by State</a> › <span>{n}</span>
      </nav>

      <header class="section">
        <h1>{n} Sales Tax Calculator</h1>
        <p class="lead">{lead}</p>
      </header>

      <main>
        <section class="calc-grid" aria-label="{n} sales tax calculator">
          <div class="calc-card">
            <h2>Your Numbers</h2>

            <div class="mode-row" role="radiogroup" aria-label="Mode">
              <label><input type="radio" name="mode" value="add" checked onchange="calc()" /> Add tax to a price</label>
              <label><input type="radio" name="mode" value="remove" onchange="calc()" /> Remove tax from a total</label>
            </div>

            <label for="amount" class="field-label" id="amountLabel">Price Before Tax ($)</label>
            <input type="number" id="amount" inputmode="decimal" value="100" oninput="calc()" />

            <label for="state" class="field-label">{n} Statewide Rate (%)</label>
            <input type="number" id="state" inputmode="decimal" step="0.001" value="{rate}" oninput="calc()" />
            <div class="field-hint">Rate verified {human(VERIFIED)}.</div>

            <label for="local" class="field-label">Local Rate (%)</label>
            <input type="number" id="local" inputmode="decimal" step="0.001" value="{ex_local if ex_local > 0 else 0}" oninput="calc()" />
            <div class="field-hint">Pre-filled with the {n} average. For an exact rate, look up the address with the
              <a href="{SRC['agencies']['url']}" rel="nofollow noopener" target="_blank">{n} tax agency</a>.</div>
          </div>

          <div class="calc-card">
            <h2>Results</h2>
            <div class="result-row">
              <div class="result-label" id="totalLabel">Total Price With Tax</div>
              <div class="result-value" id="total" data-primary>—</div>
            </div>
            <div class="result-row">
              <div class="result-label">Total Sales Tax</div>
              <div class="result-value" id="tax">—</div>
            </div>
            <div class="result-row">
              <div class="result-label">State Tax</div>
              <div class="result-value" id="stax">—</div>
            </div>
            <div class="result-row">
              <div class="result-label">Local Tax</div>
              <div class="result-value" id="ltax">—</div>
            </div>
            <div class="result-row">
              <div class="result-label">Combined Rate</div>
              <div class="result-value" id="comb">—</div>
            </div>
          </div>
        </section>

        <section class="section">
          <h2>{n} Sales Tax Rates</h2>
          <div class="article-table-wrap">
            <table>
              <thead><tr><th>Rate</th><th>{n}</th></tr></thead>
              <tbody>
                <tr><td>Statewide rate</td><td>{pct(rate)}</td></tr>
                <tr><td>Average local rate</td><td>{pct(local)}</td></tr>
                <tr><td>Average combined rate</td><td>{pct(comb)}</td></tr>
              </tbody>
            </table>
          </div>
          {rank_line}
          <ul>
{notes}
          </ul>
          <p class="verified">Rates as of {human(AS_OF)}; verified against two sources on {human(VERIFIED)}. Average local rates are population-weighted.</p>
        </section>

        <section class="section">
          <h2>Example: $100 Purchase in {n}</h2>
          <p>
            At the statewide rate of {pct(rate)} plus the average local rate of {pct(ex_local)}, sales tax on a $100.00 purchase
            is <strong>${ex_tax:,.2f}</strong>, for a total of <strong>${ex_amt + ex_tax:,.2f}</strong>.
          </p>
          <p>
            Running a promotion? Apply the discount before tax in most cases. See
            <a href="/sales-tax-discount-order-of-operations.html">sales tax and discount order</a>.
          </p>
        </section>

        <section class="section">
          <h2>Frequently Asked Questions</h2>
{faq_html}
        </section>

        <section class="section">
          <h2>Sources</h2>
          <ul>
            <li><a href="{SRC['primary']['url']}" rel="nofollow noopener" target="_blank">{html.escape(SRC['primary']['name'])}</a></li>
            <li><a href="{SRC['secondary']['url']}" rel="nofollow noopener" target="_blank">{html.escape(SRC['secondary']['name'])}</a></li>
            <li><a href="{SRC['agencies']['url']}" rel="nofollow noopener" target="_blank">{html.escape(SRC['agencies']['name'])}</a></li>
          </ul>
          <p>Rates change. For filing or collecting tax, confirm the rate with the {n} tax agency. This page is for estimates, not tax advice.</p>
        </section>

        <section class="section">
          <h2>Related</h2>
          <ul class="section-link-list">
            <li><a href="/sales-tax-by-state.html">Sales Tax Rates by State (all 50 + DC)</a></li>
            <li><a href="/sales-tax-calculator.html">Sales Tax Calculator</a></li>
            <li><a href="/discount-calculator.html">Discount Calculator</a></li>
            <li><a href="/profit-margin-calculator.html">Profit Margin Calculator</a></li>
          </ul>
        </section>
      </main>
    </div>
  </div>

  {FOOTER}

  <script>
    var SCHEDULE = {sched};
    (function () {{
      var today = new Date().toISOString().slice(0, 10);
      SCHEDULE.forEach(function (c) {{ if (today >= c.from) document.getElementById("state").value = c.rate; }});
    }})();
    function num(id) {{ return parseFloat(document.getElementById(id).value); }}
    function usd(x) {{ return x.toLocaleString("en-US", {{ style: "currency", currency: "USD" }}); }}
    function set(id, v) {{ document.getElementById(id).innerText = v; }}
    function calc() {{
      var remove = document.querySelector('input[name="mode"]:checked').value === "remove";
      document.getElementById("amountLabel").innerText = remove ? "Total Including Tax ($)" : "Price Before Tax ($)";
      document.getElementById("totalLabel").innerText = remove ? "Price Before Tax" : "Total Price With Tax";
      var a = num("amount"), s = num("state"), l = num("local");
      if (!isFinite(a) || !isFinite(s) || !isFinite(l) || a < 0 || s < 0 || l < 0) {{
        ["total", "tax", "stax", "ltax", "comb"].forEach(function (id) {{ set(id, "—"); }}); return;
      }}
      var r = (s + l) / 100, base = remove ? a / (1 + r) : a;
      var st = base * s / 100, lt = base * l / 100;
      set("total", usd(remove ? base : base + st + lt));
      set("tax", usd(st + lt)); set("stax", usd(st)); set("ltax", usd(lt));
      set("comb", (s + l).toFixed(3).replace(/\\.?0+$/, "") + "%");
    }}
    calc();
    (function () {{ var el = document.getElementById("sbcYear"); if (el) el.textContent = new Date().getFullYear(); }})();
  </script>
  <script src="/nav.js" defer></script>
  <script src="/results-bar.js" defer></script>
</body>
</html>
'''


def hub():
    rows = "\n".join(
        f'              <tr><td><a href="/{s["slug"]}">{s["name"]}</a></td><td>{pct(s["statewide_rate"])}</td>'
        f'<td>{pct(s["avg_local_rate"])}</td><td>{pct(s["avg_combined_rate"])}</td></tr>' for s in STATES)
    top = sorted(STATES, key=lambda s: -s["avg_combined_rate"])[:5]
    none = [s["name"] for s in STATES if s["statewide_rate"] == 0]
    title = f"Sales Tax Rates by State ({VERIFIED.year}) + Free State Calculators"
    desc = f"Statewide, average local and combined sales tax rates for all 50 states and DC, with a free sales tax calculator for each state. Verified {human(VERIFIED)}."
    url = BASE + "sales-tax-by-state.html"
    return f'''<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{title}</title>
  <meta name="description" content="{desc}" />
  <meta name="robots" content="index,follow" />
  <link rel="canonical" href="{url}" />
  <link rel="icon" href="/favicon.svg" type="image/svg+xml" />
  <link rel="icon" href="/favicon.ico" sizes="any" />
  <meta property="og:type" content="website" />
  <meta property="og:title" content="{title}" />
  <meta property="og:description" content="{desc}" />
  <meta property="og:url" content="{url}" />
  <link rel="stylesheet" href="styles.css" />
  <style>
    @media (max-width: 600px) {{
      .state-table th, .state-table td {{ padding: 8px 6px; font-size: 14px; }}
    }}
  </style>
</head>

{NAV}<div class="wrap">
    <header>
      <h1>Sales Tax Rates by State</h1>
      <p class="lead">
        Statewide, average local and average combined sales tax rates for all 50 states and Washington, DC.
        Click a state for a free calculator with its rate built in.
      </p>
    </header>

    <main>
      <section class="section">
        <h2>{VERIFIED.year} Sales Tax Rates for All 50 States + DC</h2>
        <div class="article-table-wrap">
          <table class="state-table">
            <thead><tr><th>State</th><th>State</th><th>Avg. local</th><th>Combined</th></tr></thead>
            <tbody>
{rows}
            </tbody>
          </table>
        </div>
        <p class="verified">Rates as of {human(AS_OF)}; verified against two sources on {human(VERIFIED)}.
          Statewide rates for California, Utah and Virginia include mandatory statewide local add-ons.</p>
      </section>

      <section class="section">
        <h2>Highest and Lowest Sales Tax States</h2>
        <p>Highest average combined rates: {", ".join(f"{s['name']} ({pct(s['avg_combined_rate'])})" for s in top)}.</p>
        <p>No statewide sales tax: {", ".join(none)}. Alaska still allows local sales taxes.</p>
      </section>

      <section class="section">
        <h2>Sources</h2>
        <ul>
          <li><a href="{SRC['primary']['url']}" rel="nofollow noopener" target="_blank">{html.escape(SRC['primary']['name'])}</a></li>
          <li><a href="{SRC['secondary']['url']}" rel="nofollow noopener" target="_blank">{html.escape(SRC['secondary']['name'])}</a></li>
          <li><a href="{SRC['agencies']['url']}" rel="nofollow noopener" target="_blank">{html.escape(SRC['agencies']['name'])}</a></li>
        </ul>
        <p>Rates change. Confirm with the state tax agency before filing or collecting tax.</p>
      </section>
    </main>
  </div>

  {FOOTER}
  <script>(function () {{ var el = document.getElementById("sbcYear"); if (el) el.textContent = new Date().getFullYear(); }})();</script>
  <script src="/nav.js" defer></script>
</body>
</html>
'''


for s in STATES:
    (ROOT / s["slug"]).write_text(page(s))
(ROOT / "sales-tax-by-state.html").write_text(hub())

# keep sitemap in sync (lastmod = verified date for these pages)
sm = ROOT / "sitemap.xml"
x = sm.read_text()
for slug in ["sales-tax-by-state.html"] + [s["slug"] for s in STATES]:
    loc = BASE + slug
    entry = f"\n  <url>\n    <loc>{loc}</loc>\n    <lastmod>{data['verified']}</lastmod>\n    <changefreq>monthly</changefreq>\n    <priority>0.6</priority>\n  </url>\n"
    if f"<loc>{loc}</loc>" in x:
        x = re.sub(rf"(<loc>{re.escape(loc)}</loc>\s*<lastmod>)[^<]*", rf"\g<1>{data['verified']}", x)
    else:
        x = x.replace("</urlset>", entry + "</urlset>")
sm.write_text(x)
print(f"built {len(STATES)} state pages + hub")
