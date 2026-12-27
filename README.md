# Loonie Math

Everyday money calculators for Canada: pay, tax refund, RRSP, self-employed tax, benefits, savings, debt, mortgage, sales tax and more. Plain HTML, CSS and JavaScript, with no build tools.

- `rates.js`: every tax rate and limit, for this year and the year people are filing for. **Update it each January** (add the new year, change `now`). Child benefit amounts change each July.
- `calc.js`: the calculators.
- `make-pages.py`: the words and tables on every page. Run `python3 make-pages.py` after changing it or `rates.js`.

Look at it on your computer: `python3 -m http.server 8010`, then open http://127.0.0.1:8010

The font is Figtree, under the licence in `font-licence.txt`.
