"""Builds Superstore_India_Control_Room.twbx: crimson/black/grey palettes, Tableau Light/Book fonts, transparent sheets,
"Display" text sheets, and two floating dashboards (live charts / charts baked into the image) over a background image.
Generated without Tableau; checked by tests/test_workbook.py. Run from the project root after gen_india.py."""
import json, os, re, zipfile
import pandas as pd
import xml.etree.ElementTree as ET

DATA = "data"
OUT_TWB, OUT_TWBX = "Superstore_India_Control_Room.twb", "tableau/Superstore_India_Control_Room.twbx"
IMAGES = {"native": "dashboard_background_native.png", "polished": "dashboard_background_polished.png"}   # assets/ -> Image/
VER = "10.5"
DATE_COLS = {"order_date", "ship_date", "return_opened", "return_closed"}
DIM_NUM = {"point_order", "x", "y"}
GEO = {"country": "[Country].[Name]", "state": "[State].[Name]", "city": "[City].[Name]"}

# ---- design tokens (single tone) ----
INK, GREY, MUTE, TRACK, STRIP, ACCENT = "#111111", "#6B6B6F", "#9A9AA0", "#E3E3E5", "#CFCFD2", "#C9184A"
LIGHT, BOOK, MEDIUM = "Tableau Light", "Tableau Book", "Tableau Medium"

def title(n): return n.replace("_", " ").title()

class DS:
    def __init__(self, key, caption, filename, calcs):
        self.key, self.caption, self.filename = key, caption, filename
        self.name = "federated." + (key + "0" * 26)[:26]
        self.conn = "textscan." + (key + "9" * 26)[:26]
        df = pd.read_csv(os.path.join(DATA, filename)); self.df = df; self.cols = {}; self.palettes = {}
        for i, c in enumerate(df.columns):
            s = df[c]
            dt = "date" if c in DATE_COLS else "integer" if pd.api.types.is_integer_dtype(s) else "real" if pd.api.types.is_float_dtype(s) else "string"
            if dt == "string": role, typ = "dimension", "nominal"
            elif dt == "date" or c in DIM_NUM: role, typ = "dimension", "ordinal"
            else: role, typ = "measure", "quantitative"
            self.cols[c] = dict(name=c, dtype=dt, role=role, type=typ, caption=title(c), ordinal=i, semantic=GEO.get(c), calc=None)
        for name, dt, role, typ, formula, caption, fm in calcs:
            self.cols[name] = dict(name=name, dtype=dt, role=role, type=typ, caption=caption or name, ordinal=None, semantic=None, calc=formula, fmt=fm)
    def ref(self, inst): return f"[{self.name}].[{inst}]"

def col_el(c):
    a = dict(datatype=c["dtype"], name=f"[{c['name']}]", role=c["role"], type=c["type"])
    if c.get("caption") and c["caption"] != c["name"]: a["caption"] = c["caption"]
    if c.get("semantic"): a["semantic-role"] = c["semantic"]
    if c.get("calc") and c.get("fmt"): a["default-format"] = c["fmt"]
    el = ET.Element("column", {k: a[k] for k in sorted(a)})
    if c.get("calc"): ET.SubElement(el, "calculation", {"class": "tableau", "formula": c["calc"]})
    return el

REMOTE = {"string": ("129", "string"), "integer": ("20", "integer"), "real": ("5", "real"), "date": ("133", "date")}

def datasource_el(ds):
    d = ET.Element("datasource", {"caption": ds.caption, "inline": "true", "name": ds.name, "version": VER})
    conn = ET.SubElement(d, "connection", {"class": "federated"})
    nc = ET.SubElement(conn, "named-connections")
    n = ET.SubElement(nc, "named-connection", {"caption": ds.caption, "name": ds.conn})
    ET.SubElement(n, "connection", {"class": "textscan", "directory": "Data", "filename": ds.filename, "password": "", "server": ""})
    rel = ET.SubElement(conn, "relation", {"connection": ds.conn, "name": ds.filename, "table": f"[{ds.filename.replace('.csv', '#csv')}]", "type": "table"})
    cols = ET.SubElement(rel, "columns", {"character-set": "UTF-8", "header": "yes", "locale": "en_US", "separator": ","})
    base = [c for c in ds.cols.values() if c["ordinal"] is not None]
    for c in base: ET.SubElement(cols, "column", {"datatype": c["dtype"], "name": c["name"], "ordinal": str(c["ordinal"])})
    cm = ET.SubElement(conn, "cols")
    for c in base: ET.SubElement(cm, "map", {"key": f"[{c['name']}]", "value": f"[{ds.filename}].[{c['name']}]"})
    mr = ET.SubElement(conn, "metadata-records")
    for c in base:
        rt, lt = REMOTE[c["dtype"]]
        rec = ET.SubElement(mr, "metadata-record", {"class": "column"})
        for tag, val in [("remote-name", c["name"]), ("remote-type", rt), ("local-name", f"[{c['name']}]"), ("parent-name", f"[{ds.filename}]"),
                         ("remote-alias", c["name"]), ("ordinal", str(c["ordinal"])), ("local-type", lt),
                         ("aggregation", "Sum" if c["role"] == "measure" else "Count"), ("contains-null", "true")]:
            ET.SubElement(rec, tag).text = val
    ET.SubElement(d, "aliases", {"enabled": "yes"})
    for c in ds.cols.values(): d.append(col_el(c))
    ET.SubElement(d, "layout", {"dim-ordering": "alphabetic", "dim-percentage": "0.5", "measure-ordering": "alphabetic", "measure-percentage": "0.4", "show-structure": "true"})
    if ds.palettes:   # persistent explicit colour mappings (crimson / black / grey)
        st = ET.SubElement(d, "style"); sr = ET.SubElement(st, "style-rule", {"element": "mark"})
        for field, mapping in ds.palettes.items():
            enc = ET.SubElement(sr, "encoding", {"attr": "color", "field": f"[{field}]", "type": "palette"})
            for bucket, color in mapping.items():
                m = ET.SubElement(enc, "map", {"to": color}); ET.SubElement(m, "bucket").text = bucket
    return d

# ---- explicit colour mappings per field (bucket text as Tableau stores it) ----
Q = lambda s: f'"{s}"'
PALETTES = {
    "is_repeat_customer": {Q("Repeat"): INK, Q("New"): TRACK},
    "Flag Outcome": {Q("Loss-making"): INK, Q("False alarm"): TRACK},
    "This Week": {"true": INK, "false": STRIP},
    "Close Timing": {Q("Late"): ACCENT, Q("On time"): STRIP},
    "Return Strip Tone": {Q("Late"): ACCENT, Q("This week"): INK, Q("Earlier"): STRIP},
    "element": {Q("Track"): TRACK, Q("Value"): INK, Q("Target"): ACCENT, Q("Needle"): INK},
    "Region Status": {Q("Needs attention"): ACCENT, Q("Clear"): GREY},
}
for t in ("Repeat", "OnTime", "Discount", "Profit", "Returns"):
    PALETTES[f"{t} Delta Tone"] = {Q("ok"): GREY, Q("bad"): ACCENT}

MODES = {"sum": ("sum", "Sum", "qk", "quantitative"), "avg": ("avg", "Avg", "qk", "quantitative"),
         "none_n": ("none", "None", "nk", "nominal"), "none_o": ("none", "None", "ok", "ordinal"), "none_q": ("none", "None", "qk", "quantitative"),
         "tmn": ("tmn", "Month-Trunc", "qk", "quantitative"), "tdy": ("tdy", "Day-Trunc", "qk", "quantitative"),
         "usr_q": ("usr", "User", "qk", "quantitative"), "usr_n": ("usr", "User", "nk", "nominal")}
CONT = {"sum", "avg", "usr_q", "none_q", "tmn", "tdy"}   # continuous pills (axes get hidden)

def inst(field, mode):
    p, der, suf, typ = MODES[mode]; name = f"{p}:{field}:{suf}"
    return name, dict(column=f"[{field}]", derivation=der, name=f"[{name}]", pivot="key", type=typ)

def closure(ds, fields):
    seen, stack = set(), list(fields)
    while stack:
        f = stack.pop()
        if f in seen or f not in ds.cols: continue
        seen.add(f)
        if ds.cols[f].get("calc"): stack += re.findall(r"\[([^\]]+)\]", ds.cols[f]["calc"])
    return seen

def fmt(parent, attr, value, **extra):
    a = {"attr": attr}; a.update(extra); a["value"] = value
    ET.SubElement(parent, "format", a)

def label_el(ds, runs):
    cl = ET.Element("customized-label"); ft = ET.SubElement(cl, "formatted-text")
    for r in runs:
        kind = r[0]
        if kind == "nl": ET.SubElement(ft, "run").text = "Æ\n"; continue
        run = ET.SubElement(ft, "run", {k: str(v) for k, v in r[-1].items()})
        if kind == "f": n, _ = inst(r[1][0], r[1][1]); run.text = f"<{ds.ref(n)}>"
        else: run.text = r[1]
    return cl

def display_label_el(ds, field, mode, st):
    """Display sheets write the field reference as three runs: '<', the field, '>'."""
    cl = ET.Element("customized-label"); ft = ET.SubElement(cl, "formatted-text"); n, _ = inst(field, mode)
    for text in ("<", ds.ref(n), ">"): ET.SubElement(ft, "run", {k: str(v) for k, v in st.items()}).text = text
    return cl

def worksheet_el(ds, sp):
    ws = ET.Element("worksheet", {"name": sp["name"]})
    lo = ET.SubElement(ws, "layout-options"); t = ET.SubElement(lo, "title"); ft = ET.SubElement(t, "formatted-text")
    ET.SubElement(ft, "run", {"fontname": BOOK, "fontsize": "12", "fontcolor": GREY}).text = sp["title"]
    table = ET.SubElement(ws, "table"); view = ET.SubElement(table, "view")
    ET.SubElement(ET.SubElement(view, "datasources"), "datasource", {"caption": ds.caption, "name": ds.name})
    pills = list(sp.get("rows", [])) + list(sp.get("cols", []))
    for k in ("color", "size", "path"):
        if sp.get(k): pills.append(sp[k])
    pills += [(f, "none_n") for f in sp.get("also_color", [])] + sp.get("extra_deps", [])
    pills += sp.get("text", []) + sp.get("lod", []) + [(f[0], f[1]) for f in sp.get("filters", [])]
    insts, fields = {}, set()
    for field, mode in pills:
        n, a = inst(field, mode); fields.add(field); insts[n] = a
    fields = closure(ds, fields)
    dep = ET.SubElement(view, "datasource-dependencies", {"datasource": ds.name})
    for f in sorted(fields): dep.append(col_el(ds.cols[f]))
    for n in sorted(insts): ET.SubElement(dep, "column-instance", insts[n])
    sliced = []
    for field, mode, members in sp.get("filters", []):
        n, _ = inst(field, mode)
        flt = ET.SubElement(view, "filter", {"class": "categorical", "column": ds.ref(n)})
        par = ET.SubElement(flt, "groupfilter", {"function": "union"}) if len(members) > 1 else flt
        for m in members:
            mem = ("true" if m else "false") if isinstance(m, bool) else (f'"{m}"' if isinstance(m, str) else str(m))
            ET.SubElement(par, "groupfilter", {"function": "member", "level": f"[{n}]", "member": mem})
        sliced.append(n)
    if sliced and not sp.get("display"):
        sl = ET.SubElement(view, "slices")
        for n in sliced: ET.SubElement(sl, "column").text = ds.ref(n)
    ET.SubElement(view, "aggregation", {"value": "true"})

    # ---- table-level style: transparent sheet, no gridlines, no axes, no headers, fixed fonts ----
    style = ET.SubElement(table, "style")
    align = sp.get("align", "center")
    if sp.get("mark") == "Text":
        r = ET.SubElement(style, "style-rule", {"element": "cell"})
        fmt(r, "text-align", align); fmt(r, "vertical-align", "center")
    ax = ET.SubElement(style, "style-rule", {"element": "axis"})
    for scope, shelf in (("rows", sp.get("rows", [])), ("cols", sp.get("cols", []))):
        for field, mode in shelf:
            if mode in CONT: fmt(ax, "display", "false", **{"class": "0", "field": ds.ref(inst(field, mode)[0]), "scope": scope})
    fmt(ax, "tick-color", "#00000000")
    hd = ET.SubElement(style, "style-rule", {"element": "header"})
    for scope, shelf in (("rows", sp.get("rows", [])), ("cols", sp.get("cols", []))):
        for field, mode in shelf:
            if mode not in CONT: fmt(hd, "display", "false", field=ds.ref(inst(field, mode)[0]))
    if sp.get("display"):
        for field, mode, _ in sp.get("filters", []):
            if mode not in CONT: fmt(hd, "display", "false", field=ds.ref(inst(field, mode)[0]))
    if len(hd) == 0: style.remove(hd)
    r = ET.SubElement(style, "style-rule", {"element": "table"}); fmt(r, "background-color", "#00000000")
    r = ET.SubElement(style, "style-rule", {"element": "worksheet"})
    fam, size, colr = sp["display"] if sp.get("display") else (BOOK, "12", GREY)
    fmt(r, "font-family", fam); fmt(r, "font-size", size); fmt(r, "color", colr)
    fmt(r, "display-field-labels", "false", scope="cols"); fmt(r, "display-field-labels", "false", scope="rows")
    r = ET.SubElement(style, "style-rule", {"element": "gridline"})
    for sc in ("cols", "rows"): fmt(r, "stroke-size", "0", scope=sc); fmt(r, "line-visibility", "off", scope=sc)
    r = ET.SubElement(style, "style-rule", {"element": "zeroline"})
    for sc in ("cols", "rows"): fmt(r, "line-visibility", "off", scope=sc)

    # ---- explicit colour mappings (stored on the data source) ----
    cp = sp.get("color"); pals = []
    for f, mode in [(f, "none_n") for f in sp.get("also_color", [])] + ([tuple(cp)] if cp else []):
        if f in PALETTES:
            n = inst(f, mode)[0]; ds.palettes[n] = PALETTES[f]; pals.append((n, PALETTES[f]))
    def palette_rules(parent):
        for n, mapping in pals:
            enc = ET.SubElement(parent, "encoding", {"attr": "color", "field": ds.ref(n), "type": "palette"})
            for bucket, color in mapping.items(): ET.SubElement(ET.SubElement(enc, "map", {"to": color}), "bucket").text = bucket
    if sp.get("mark") != "Text" and pals: palette_rules(ET.SubElement(style, "style-rule", {"element": "mark"}))

    panes = ET.SubElement(table, "panes"); pane = ET.SubElement(panes, "pane", {"selection-relaxation-option": "selection-relaxation-allow"})
    pv = ET.SubElement(pane, "view"); ET.SubElement(pv, "breakdown", {"value": "auto"})
    ET.SubElement(pane, "mark", {"class": sp.get("mark", "Automatic")})
    enc = ET.SubElement(pane, "encodings")
    for k in ("color", "size", "path"):
        if sp.get(k): ET.SubElement(enc, k, {"column": ds.ref(inst(*sp[k])[0])})
    for p in sp.get("text", []): ET.SubElement(enc, "text", {"column": ds.ref(inst(*p)[0])})
    for p in sp.get("lod", []): ET.SubElement(enc, "lod", {"column": ds.ref(inst(*p)[0])})
    if len(enc) == 0: pane.remove(enc)
    if sp.get("display"): pane.append(display_label_el(ds, *sp["text"][0], {"fontname": fam, "fontsize": size, "fontcolor": colr}))
    elif sp.get("label"): pane.append(label_el(ds, sp["label"]))
    ps = ET.SubElement(pane, "style")
    if sp.get("display"):          # Display sheets: cell, worksheet font, mark colour = text colour
        r = ET.SubElement(ps, "style-rule", {"element": "cell"}); fmt(r, "text-align", align); fmt(r, "vertical-align", "center")
        r = ET.SubElement(ps, "style-rule", {"element": "worksheet"}); fmt(r, "font-size", size); fmt(r, "font-family", fam); fmt(r, "color", colr)
        r = ET.SubElement(ps, "style-rule", {"element": "mark"}); fmt(r, "mark-color", colr); fmt(r, "mark-labels-show", "true")
    else:
        mk = ET.SubElement(ps, "style-rule", {"element": "mark"})
        if sp.get("mark_color"): fmt(mk, "mark-color", sp["mark_color"])
        if sp.get("mark") != "Text": fmt(mk, "mark-labels-show", "false"); palette_rules(mk)
        if sp.get("mark_size"): fmt(mk, "size", sp["mark_size"])
        if len(mk) == 0: ps.remove(mk)
        if sp.get("mark") == "Text":
            r = ET.SubElement(ps, "style-rule", {"element": "cell"}); fmt(r, "text-align", align); fmt(r, "vertical-align", "center")
    if len(ps) == 0: pane.remove(ps)
    def shelf(tag, items):
        el = ET.SubElement(table, tag); refs = [ds.ref(inst(*p)[0]) for p in items]
        el.text = "" if not refs else refs[0] if len(refs) == 1 else "(" + " * ".join(refs) + ")"
    shelf("rows", sp.get("rows", [])); shelf("cols", sp.get("cols", []))
    return ws

# ---- floating dashboard: a layout-basic zone holding the background image, then floating sheet zones beside it ----
ZSTYLE = [("border-style", "none"), ("border-width", "0"), ("margin", "0"), ("padding", "0")]
def dashboard_el(name, layout, dsrefs, W, H, image):
    d = ET.Element("dashboard", {"name": name}); ET.SubElement(d, "style")
    ET.SubElement(d, "size", {"maxheight": str(H), "maxwidth": str(W), "minheight": str(H), "minwidth": str(W)})
    dd = ET.SubElement(d, "datasources")
    for cap, nm in dsrefs: ET.SubElement(dd, "datasource", {"caption": cap, "name": nm})
    zones = ET.SubElement(d, "zones")
    root = ET.SubElement(zones, "zone", {"x": "0", "y": "0", "w": "100000", "h": "100000", "id": "1", "type": "layout-basic"})
    ET.SubElement(root, "zone", {"x": "0", "y": "0", "w": "100000", "h": "100000", "id": "2", "type": "bitmap", "param": image, "is-scaled": "1"})
    used = []
    for i, (sheet, x, y, w, h) in enumerate(layout, start=3):
        z = ET.SubElement(zones, "zone", {"x": str(x), "y": str(y), "w": str(w), "h": str(h), "id": str(i), "name": sheet, "show-title": "false",
                                          "is-floating": "true", "floating-order": str(i)})
        zs = ET.SubElement(z, "zone-style")
        for k, v in ZSTYLE: fmt(zs, k, v)
        used.append(sheet)
    return d, used

def window_ws(name):
    w = ET.Element("window", {"class": "worksheet", "name": name}); cards = ET.SubElement(w, "cards")
    left = ET.SubElement(cards, "edge", {"name": "left"}); s = ET.SubElement(left, "strip", {"size": "160"})
    for c in ("pages", "filters", "marks"): ET.SubElement(s, "card", {"type": c})
    top = ET.SubElement(cards, "edge", {"name": "top"})
    for size, c in (("2147483647", "columns"), ("2147483647", "rows"), ("31", "title")): ET.SubElement(ET.SubElement(top, "strip", {"size": size}), "card", {"type": c})
    return w

def window_db(name, sheets):
    w = ET.Element("window", {"class": "dashboard", "maximized": "true", "name": name}); vp = ET.SubElement(w, "viewpoints")
    for s in sheets: ET.SubElement(ET.SubElement(vp, "viewpoint", {"name": s}), "zoom", {"type": "entire-view"})
    ET.SubElement(w, "active", {"id": "-1"})
    dp = ET.SubElement(w, "device-preview", {"visible": "false"}); ET.SubElement(dp, "device", {"is-portrait": "false", "name": "iPhone 6 Plus", "type": "Phone"})
    return w

# ============================================================================== definitions
TW0, TW1, LW0, LW1, STRIP0 = "2026-11-23", "2026-11-29", "2026-11-16", "2026-11-22", "2026-08-10"
C = lambda n, dt, role, typ, f, cap=None, fm=None: (n, dt, role, typ, f, cap, fm)
M = lambda n, f, cap=None, fm=None: C(n, "real", "measure", "quantitative", f, cap, fm)
Mi = lambda n, f, cap=None: C(n, "integer", "measure", "quantitative", f, cap)
B = lambda n, f, cap=None: C(n, "boolean", "dimension", "nominal", f, cap)
S = lambda n, f, cap=None: C(n, "string", "dimension", "nominal", f, cap)
wk = lambda col, a, b: f'[{col}] >= DATE("{a}") AND [{col}] <= DATE("{b}")'
def tone(tag, delta_field, bad_when_up=False):
    return S(f"{tag} Delta Tone", f'IF [{delta_field}] >= 0 THEN "{"bad" if bad_when_up else "ok"}" ELSE "{"ok" if bad_when_up else "bad"}" END')
STR1 = lambda x: f"STR(ROUND({x} * 100, 1))"
ord_calcs = [
 Mi("Promised Days", 'CASE [ship_mode] WHEN "Same Day" THEN 1 WHEN "First Class" THEN 3 WHEN "Second Class" THEN 5 ELSE 7 END'),
 Mi("Ship Lag", "DATEDIFF('day', [order_date], [ship_date])"),
 Mi("Shipped Late", "IF ISNULL([ship_date]) THEN NULL ELSEIF [Ship Lag] > [Promised Days] THEN 1 ELSE 0 END"),
 Mi("Lines Shipped", "IF NOT ISNULL([ship_date]) THEN 1 ELSE 0 END"),
 Mi("Flagged", "IF [discount] >= 0.3 THEN 1 ELSE 0 END"),
 Mi("Confirmed Row", "IF [discount] >= 0.3 AND [profit] < 0 THEN 1 ELSE 0 END"),
 B("This Week", wk("order_date", TW0, TW1)), B("Last Week", wk("order_date", LW0, LW1)),
 B("This Week Ship", wk("ship_date", TW0, TW1)), B("Last Week Ship", wk("ship_date", LW0, LW1)),
 B("In Strip", f'[order_date] >= DATE("{STRIP0}")'),
 S("Flag Outcome", 'IF [discount] >= 0.3 THEN (IF [profit] < 0 THEN "Loss-making" ELSE "False alarm" END) END'),
 M("Region OnTime", "{ FIXED [region] : 1 - SUM(IF [This Week Ship] THEN [Shipped Late] END) / SUM(IF [This Week Ship] THEN [Lines Shipped] END) }"),
 M("Region Margin", "{ FIXED [region] : SUM(IF [This Week] THEN [profit] END) / SUM(IF [This Week] THEN [sales] END) }"),
 M("Region Confirmed", "{ FIXED [region] : SUM(IF [This Week] THEN [Confirmed Row] END) }"),
 Mi("Region Needs", "IF [Region OnTime] < 0.88 OR [Region Margin] < 0.05 OR [Region Confirmed] >= 6 THEN 1 ELSE 0 END"),
 M("Profit TW L", "SUM(IF [This Week] THEN [profit] END) / 100000"),
 M("Profit LW L", "SUM(IF [Last Week] THEN [profit] END) / 100000"),
 M("Profit Delta L", "[Profit TW L] - [Profit LW L]"),
 M("Profit Last Month L", f'SUM(IF DATETRUNC(\'month\', [order_date]) = DATEADD(\'month\', -1, DATETRUNC(\'month\', DATE("{TW1}"))) THEN [profit] END) / 100000'),
 M("Repeat Sales L", 'SUM(IF [This Week] AND [is_repeat_customer] = "Repeat" THEN [sales] END) / 100000'),
 M("New Sales L", 'SUM(IF [This Week] AND [is_repeat_customer] = "New" THEN [sales] END) / 100000'),
 M("Repeat Share TW", 'SUM(IF [This Week] AND [is_repeat_customer] = "Repeat" THEN [sales] END) / SUM(IF [This Week] THEN [sales] END)'),
 M("Repeat Share LW", 'SUM(IF [Last Week] AND [is_repeat_customer] = "Repeat" THEN [sales] END) / SUM(IF [Last Week] THEN [sales] END)'),
 M("Repeat Share Delta", "[Repeat Share TW] - [Repeat Share LW]"),
 M("OnTime TW", "1 - SUM(IF [This Week Ship] THEN [Shipped Late] END) / SUM(IF [This Week Ship] THEN [Lines Shipped] END)"),
 M("OnTime LW", "1 - SUM(IF [Last Week Ship] THEN [Shipped Late] END) / SUM(IF [Last Week Ship] THEN [Lines Shipped] END)"),
 M("OnTime Delta", "[OnTime TW] - [OnTime LW]"),
 M("Late Lines TW", "SUM(IF [This Week Ship] THEN [Shipped Late] END)"),
 M("East Late Share", 'SUM(IF [This Week Ship] AND [region] = "East" THEN [Shipped Late] END) / [Late Lines TW]'),
 M("Avg Discount TW", "AVG(IF [This Week] THEN [discount] END)"),
 M("Avg Discount LW", "AVG(IF [Last Week] THEN [discount] END)"),
 M("Avg Discount Delta", "[Avg Discount TW] - [Avg Discount LW]"),
 M("Flagged TW", "SUM(IF [This Week] THEN [Flagged] END)"),
 M("Confirmed TW", "SUM(IF [This Week] THEN [Confirmed Row] END)"),
 S("Repeat Text", STR1("[Repeat Share TW]") + ' + "%"'),
 S("Repeat Subline", '"₹" + STR(ROUND([Repeat Sales L], 1)) + " L repeat · ₹" + STR(ROUND([New Sales L], 1)) + " L new"'),
 S("Repeat Delta Text", '(IF [Repeat Share Delta] >= 0 THEN "▲ " ELSE "▼ " END) + ' + STR1("ABS([Repeat Share Delta])") + ' + " pts vs last wk"'),
 S("OnTime Text", STR1("[OnTime TW]") + ' + "%"'),
 S("Late Subline", 'STR([Late Lines TW]) + " late lines · " + STR(ROUND([East Late Share]*100,0)) + "% from East"'),
 S("OnTime Delta Text", '(IF [OnTime Delta] >= 0 THEN "▲ " ELSE "▼ " END) + ' + STR1("ABS([OnTime Delta])") + ' + " pts vs last wk"'),
 S("Discount Text", STR1("[Avg Discount TW]") + ' + "%"'),
 S("Flag Subline", '"avg discount · " + STR([Flagged TW]) + " flagged, " + STR([Confirmed TW]) + " loss-making"'),
 S("Discount Delta Text", '(IF [Avg Discount Delta] >= 0 THEN "▲ " ELSE "▼ " END) + ' + STR1("ABS([Avg Discount Delta])") + ' + " pts vs last wk"'),
 S("Profit Text", '"₹" + STR(ROUND([Profit TW L], 2)) + " L"'),
 S("Profit Delta Text", '(IF [Profit Delta L] >= 0 THEN "▲ " ELSE "▼ " END) + "₹" + STR(ROUND(ABS([Profit Delta L]), 2)) + " L vs last wk"'),
 S("Last Month Text", '"₹" + STR(ROUND([Profit Last Month L], 1)) + " L"'),
 S("Headline Count", 'STR(COUNTD(IF [Region Needs] = 1 THEN [region] END)) + " of " + STR(COUNTD([region])) + " regions"'),
 S("Region Card Line", 'IF ATTR([region]) = "East" THEN "● on-time " + STR(ROUND(MAX([Region OnTime])*100,0)) + "%" '
                       'ELSEIF ATTR([region]) = "Central" THEN "● margin " + STR(ROUND(MAX([Region Margin])*100,1)) + "% · " + STR(MAX([Region Confirmed])) + " loss flags" '
                       'ELSE "✓ Clear · ₹" + STR(ROUND(SUM(IF [This Week] THEN [profit] END)/100000,1)) + " L profit" END'),
 S("Region Status", 'IF MAX([Region Needs]) = 1 THEN "Needs attention" ELSE "Clear" END'),
 S("repeat legend", 'STR(ROUND([Repeat Share TW]*100,1)) + "% repeat"'),
 S("new legend", 'STR(ROUND((1-[Repeat Share TW])*100,1)) + "% new"'),
 S("loss legend", 'STR([Confirmed TW]) + " loss-making"'),
 S("flag legend", 'STR([Flagged TW]-[Confirmed TW]) + " false alarms"'),
 tone("Repeat", "Repeat Share Delta"), tone("OnTime", "OnTime Delta"), tone("Discount", "Avg Discount Delta", True), tone("Profit", "Profit Delta L"),
]
ret_calcs = [
 Mi("One", "1"),
 B("In Strip", f'[return_closed] >= DATE("{STRIP0}")'),
 S("Close Timing", 'IF NOT ISNULL([return_closed]) THEN (IF DATEDIFF(\'day\', [return_opened], [return_closed]) > [promised_days] THEN "Late" ELSE "On time" END) END'),
 M("Closed TW", f'SUM(IF {wk("return_closed", TW0, TW1)} THEN 1 END)', "Closed this week"),
 M("Closed On Time TW", f'SUM(IF {wk("return_closed", TW0, TW1)} AND DATEDIFF(\'day\', [return_opened], [return_closed]) <= [promised_days] THEN 1 END)'),
 M("On Time Close Pct", "[Closed On Time TW] / [Closed TW]"),
 M("Opened TW", f'SUM(IF {wk("return_opened", TW0, TW1)} THEN 1 END)', "Opened this week"),
 M("Still Open", f'SUM(IF [return_opened] <= DATE("{TW1}") AND (ISNULL([return_closed]) OR [return_closed] > DATE("{TW1}")) THEN 1 END)', "Still open"),
 M("Overdue", f'SUM(IF [return_opened] <= DATE("{TW1}") AND (ISNULL([return_closed]) OR [return_closed] > DATE("{TW1}")) AND DATEDIFF(\'day\', [return_opened], DATE("{TW1}")) > [promised_days] THEN 1 END)', "Overdue"),
 S("On Time Close Text", 'STR(ROUND([On Time Close Pct] * 100, 0)) + "%"'),
 S("Return Strip Tone", f'IF [Close Timing] = "Late" THEN "Late" ELSEIF {wk("return_closed", TW0, TW1)} THEN "This week" ELSE "Earlier" END'),
 S("Closed Subline", 'STR([Closed On Time TW]) + " of " + STR([Closed TW]) + " closed on time"'),
]
dss = {"ord": DS("ord", "Orders", "superstore_india_orders.csv", ord_calcs), "ret": DS("ret", "Returns", "returns.csv", ret_calcs),
       "gauge": DS("gauge", "Gauge", "gauge_points.csv", [])}
dss["gauge"].cols["week_start"].update(dtype="string", role="dimension", type="nominal")

BIG = dict(fontname=LIGHT, fontsize="44", fontcolor=INK)
SUB = dict(fontname=BOOK, fontsize="13", fontcolor=GREY)
SMALL = dict(fontname=BOOK, fontsize="12", fontcolor=GREY)
VAL = dict(fontname=BOOK, fontsize="15", fontcolor=INK)
DELTA = dict(fontname=BOOK, fontsize="12")           # colour comes from the tone mapping (grey / crimson)
F = lambda f, m, st: ("f", (f, m), st)
T = lambda s, st: ("t", s, st)
NL = ("nl",)
WKF = ("This Week", "none_n", [True])
sheets = [
 dict(ds="ord", name="Headline", title="Headline", mark="Text", align="left", text=[("Headline Count", "usr_n")],
      label=[F("Headline Count", "usr_n", dict(fontname=BOOK, fontsize="20", fontcolor=ACCENT)), T(" need you this week.", dict(fontname=LIGHT, fontsize="20", fontcolor=INK))]),
 dict(ds="ord", name="KPI Repeat Share", title="Repeat business", mark="Text", text=[("Repeat Text", "usr_n"), ("Repeat Subline", "usr_n")],
      label=[F("Repeat Text", "usr_n", BIG), NL, F("Repeat Subline", "usr_n", SUB)]),
 dict(ds="ord", name="Repeat Delta", title="Repeat delta", mark="Text", text=[("Repeat Delta Text", "usr_n")], color=("Repeat Delta Tone", "usr_n"),
      label=[F("Repeat Delta Text", "usr_n", DELTA)]),
 dict(ds="ord", name="Repeat vs New Bar", title="Repeat vs new (share of sales)", mark="Bar", cols=[("sales", "sum")], color=("is_repeat_customer", "none_n"), filters=[WKF]),
 dict(ds="gauge", name="On-Time Gauge", title="On-time gauge", mark="Line", cols=[("x", "none_q")], rows=[("y", "none_q")], path=("point_order", "none_q"),
      color=("element", "none_n"), lod=[("element", "none_n")], filters=[("week_start", "none_n", [TW0])], mark_size="3"),
 dict(ds="ord", name="KPI On-Time", title="On-time delivery", mark="Text", text=[("OnTime Text", "usr_n"), ("Late Subline", "usr_n")],
      label=[F("OnTime Text", "usr_n", BIG), NL, F("Late Subline", "usr_n", SUB)]),
 dict(ds="ord", name="OnTime Delta", title="On-time delta", mark="Text", text=[("OnTime Delta Text", "usr_n")], color=("OnTime Delta Tone", "usr_n"),
      label=[F("OnTime Delta Text", "usr_n", DELTA)]),
 dict(ds="ord", name="KPI Discount", title="Is anything unusual?", mark="Text", text=[("Discount Text", "usr_n"), ("Flag Subline", "usr_n")],
      label=[F("Discount Text", "usr_n", BIG), NL, F("Flag Subline", "usr_n", SUB)]),
 dict(ds="ord", name="Discount Delta", title="Discount delta", mark="Text", text=[("Discount Delta Text", "usr_n")], color=("Discount Delta Tone", "usr_n"),
      label=[F("Discount Delta Text", "usr_n", DELTA)]),
 dict(ds="ord", name="Flag Outcome Bar", title="Flagged lines: loss-making vs false alarms", mark="Bar", cols=[("Flagged", "sum")], color=("Flag Outcome", "none_n"), filters=[WKF]),
 dict(ds="ord", name="KPI Profit", title="Profit this week", mark="Text", text=[("Profit Text", "usr_n")],
      label=[T("Profit this week", SMALL), NL, F("Profit Text", "usr_n", BIG)]),
 dict(ds="ord", name="Profit Delta", title="Profit delta", mark="Text", text=[("Profit Delta Text", "usr_n")], color=("Profit Delta Tone", "usr_n"),
      label=[F("Profit Delta Text", "usr_n", DELTA)]),
 dict(ds="ord", name="Profit by Category", title="Profit by category", mark="Text", align="left", rows=[("category", "none_n")],
      text=[("Profit Text", "usr_n"), ("category", "none_n")], label=[F("Profit Text", "usr_n", VAL), NL, F("category", "none_n", SMALL)]),
 dict(ds="ord", name="Last Month Profit", title="Last full month", mark="Text", align="right", text=[("Last Month Text", "usr_n")],
      label=[F("Last Month Text", "usr_n", VAL), NL, T("in October", SMALL)]),
 dict(ds="ord", name="Daily Profit Strip", title="Daily profit, last 16 weeks (this week in black)", mark="Bar", cols=[("order_date", "tdy")], rows=[("profit", "sum")],
      color=("This Week", "none_n"), filters=[("In Strip", "none_n", [True])]),
 dict(ds="ret", name="KPI Returns", title="Returns closed on time", mark="Text", text=[("On Time Close Text", "usr_n"), ("Closed Subline", "usr_n")],
      label=[T("Closed within the promised time", SMALL), NL, F("On Time Close Text", "usr_n", BIG), NL, F("Closed Subline", "usr_n", SMALL)]),
 dict(ds="ret", name="Returns Left", title="Closed and opened", mark="Text", align="left", text=[("Closed TW", "usr_q"), ("Opened TW", "usr_q")],
      label=[F("Closed TW", "usr_q", VAL), NL, T("Closed", SMALL), NL, NL, F("Opened TW", "usr_q", VAL), NL, T("Opened", SMALL)]),
 dict(ds="ret", name="Returns Right", title="Still open and overdue", mark="Text", align="right", text=[("Still Open", "usr_q"), ("Overdue", "usr_q")],
      label=[F("Still Open", "usr_q", VAL), NL, T("Still open", SMALL), NL, NL, F("Overdue", "usr_q", dict(fontname=BOOK, fontsize="15", fontcolor=ACCENT)), NL, T("Overdue", SMALL)]),
 dict(ds="ret", name="Returns Closed Strip", title="Returns closed per day, late ones in colour", mark="Bar", cols=[("return_closed", "tdy")], rows=[("One", "sum")],
      color=("Return Strip Tone", "none_n"), also_color=["Close Timing"], filters=[("In Strip", "none_n", [True])]),
 dict(ds="ord", name="Region Names", title="Regions", mark="Text", align="left", cols=[("region", "none_n")], text=[("region", "none_n")],
      label=[F("region", "none_n", dict(fontname=MEDIUM, fontsize="14", fontcolor=INK))]),
 dict(ds="ord", name="Region Status Line", title="Region status", mark="Text", align="left", cols=[("region", "none_n")], text=[("Region Card Line", "usr_n")],
      color=("Region Status", "usr_n"), label=[F("Region Card Line", "usr_n", dict(fontname=BOOK, fontsize="12"))]),
]

# ---- Display sheets: one text sheet per number/label, so the dashboards need no text objects ----
SNAP = json.load(open("kpi_snapshot.json"))                       # written by make_preview.py
BAD = {"repeat": SNAP["repeat_share"] < SNAP["repeat_prev"], "ontime": SNAP["ontime"] < SNAP["ontime_prev"],
       "discount": SNAP["avg_disc"] > SNAP["avg_disc_prev"], "profit": SNAP["profit"] < SNAP["profit_prev"]}
NEED = {r["region"]: r["need"] for r in SNAP["regions"]}
tone_c = lambda bad: ACCENT if bad else GREY
PARENT = {}
for _sp in list(sheets):                                              # a Display sheet keeps its parent sheet's field set
    PARENT.setdefault(_sp["title"], _sp)
def deps_of(sp):
    d = list(sp.get("rows", [])) + list(sp.get("cols", [])) + list(sp.get("text", [])) + ([tuple(sp["color"])] if sp.get("color") else [])
    return d
def disp(name, title, ds, field, mode, font, size, color, align="center", filt=None):
    extra = [p for p in deps_of(PARENT[title]) if p != (field, mode)] if title in PARENT else []
    sp = dict(extra_deps=extra, ds=ds, name="Display \u2022 " + name, title=title, mark="Text", align=align, text=[(field, mode)], display=(font, str(size), color))
    if filt: sp["filters"] = [(filt[0], "none_n", [filt[1]])]
    return sp
U_, N_, Q_ = "usr_n", "usr_n", "usr_q"
sheets += [
 disp("region count", "Headline", "ord", "Headline Count", U_, BOOK, 20, ACCENT, "left"),
 disp("repeat percentage", "Repeat business", "ord", "Repeat Text", U_, LIGHT, 44, INK),
 disp("repeat revenue", "Repeat business", "ord", "Repeat Subline", U_, BOOK, 13, GREY),
 disp("repeat change", "Repeat delta", "ord", "Repeat Delta Text", U_, BOOK, 12, tone_c(BAD["repeat"])),
 disp("discount percentage", "Is anything unusual?", "ord", "Discount Text", U_, LIGHT, 44, INK),
 disp("discount detail", "Is anything unusual?", "ord", "Flag Subline", U_, BOOK, 11, GREY),
 disp("discount change", "Discount delta", "ord", "Discount Delta Text", U_, BOOK, 12, tone_c(BAD["discount"])),
 disp("on-time percentage", "On-time delivery", "ord", "OnTime Text", U_, LIGHT, 42, INK),
 disp("late shipments", "On-time delivery", "ord", "Late Subline", U_, BOOK, 10, GREY),
 disp("on-time change", "On-time delta", "ord", "OnTime Delta Text", U_, BOOK, 12, tone_c(BAD["ontime"])),
 disp("weekly profit", "Profit this week", "ord", "Profit Text", U_, LIGHT, 44, INK),
 disp("profit change", "Profit delta", "ord", "Profit Delta Text", U_, BOOK, 12, tone_c(BAD["profit"])),
 disp("Furniture", "Profit by category", "ord", "Profit Text", U_, BOOK, 15, INK, "left", ("category", "Furniture")),
 disp("Office Supplies", "Profit by category", "ord", "Profit Text", U_, BOOK, 15, INK, "left", ("category", "Office Supplies")),
 disp("Technology", "Profit by category", "ord", "Profit Text", U_, BOOK, 15, INK, "right", ("category", "Technology")),
 disp("October profit", "Last full month", "ord", "Last Month Text", U_, BOOK, 15, INK, "right"),
 disp("returns percentage", "Returns closed on time", "ret", "On Time Close Text", U_, LIGHT, 44, INK),
 disp("return detail", "Returns closed on time", "ret", "Closed Subline", U_, BOOK, 12, GREY),
 disp("closed", "Closed and opened", "ret", "Closed TW", Q_, BOOK, 15, INK, "left"),
 disp("opened", "Closed and opened", "ret", "Opened TW", Q_, BOOK, 15, INK, "left"),
 disp("still open", "Still open and overdue", "ret", "Still Open", Q_, BOOK, 15, INK, "right"),
 disp("overdue", "Still open and overdue", "ret", "Overdue", Q_, BOOK, 15, ACCENT, "right"),
]
REGION_SIZE = {"East": 11, "Central": 10}                        # Central's line is the longest
sheets += [disp(r, "Region status", "ord", "Region Card Line", U_, BOOK, REGION_SIZE.get(r, 11), tone_c(NEED[r]), "left", ("region", r))
           for r in ("East", "Central", "West", "South", "North")]
sheets += [disp("repeat legend", "Repeat business", "ord", "repeat legend", U_, BOOK, 12, GREY, "left"),
           disp("new legend", "Repeat business", "ord", "new legend", U_, BOOK, 12, GREY, "right"),
           disp("loss legend", "Is anything unusual?", "ord", "loss legend", U_, BOOK, 12, GREY, "left"),
           disp("flag legend", "Is anything unusual?", "ord", "flag legend", U_, BOOK, 12, GREY, "right")]

W, H = 1288, 1010
# ---- dashboard layouts: (sheet, x, y, w, h) in 1/100000 of the 1288 x 1010 canvas, back to front ----
LAYOUTS = {
    "Control Room - Native Charts": [
        ('On-Time Gauge', 40916, 28911, 19720, 13861),
        ('Display • repeat percentage', 4814, 28614, 27484, 6931),
        ('Display • repeat revenue', 4658, 36139, 27640, 2673),
        ('Display • repeat change', 4658, 38812, 27640, 2376),
        ('Display • discount percentage', 69332, 28614, 27484, 6931),
        ('Display • discount detail', 68944, 35842, 28571, 2970),
        ('Display • discount change', 69022, 38812, 28106, 2376),
        ('Display • on-time percentage', 42935, 39703, 15916, 5941),
        ('Display • late shipments', 36879, 45545, 28183, 2673),
        ('Display • on-time change', 37112, 48911, 27562, 2475),
        ('Display • weekly profit', 16227, 62475, 20652, 6238),
        ('Display • profit change', 16615, 68911, 19876, 2475),
        ('Display • Furniture', 5901, 61485, 10093, 2772),
        ('Display • Office Supplies', 5901, 69208, 10093, 2772),
        ('Display • Technology', 39286, 61485, 10093, 2772),
        ('Display • October profit', 39053, 69208, 8463, 2772),
        ('Display • returns percentage', 64363, 62475, 20419, 6238),
        ('Display • return detail', 62189, 68911, 24689, 2574),
        ('Display • closed', 54270, 61386, 6677, 2871),
        ('Display • opened', 54270, 69109, 6677, 2871),
        ('Display • still open', 90761, 61386, 4969, 2871),
        ('Display • overdue', 90761, 69109, 4969, 2871),
        ('Display • East', 4425, 92673, 16382, 2871),
        ('Display • Central', 23525, 92475, 16693, 3069),
        ('Display • West', 43168, 92673, 16382, 2871),
        ('Display • South', 62578, 92673, 16382, 2871),
        ('Display • North', 81988, 92673, 16382, 2871),
        ('Repeat vs New Bar', 4581, 42970, 27873, 3168),
        ('Flag Outcome Bar', 69099, 42970, 27873, 3168),
        ('Daily Profit Strip', 5901, 75743, 41693, 7426),
        ('Returns Closed Strip', 54270, 75743, 41537, 7426),
        ('Display • repeat legend', 4969, 47228, 12422, 2475),
        ('Display • new legend', 19410, 47228, 12733, 2475),
        ('Display • loss legend', 69488, 47228, 13975, 2475),
        ('Display • flag legend', 82453, 47228, 14208, 2475),
    ],
    "Control Room": [
        ('Display • repeat percentage', 4814, 28614, 27484, 6931),
        ('Display • repeat revenue', 4658, 36139, 27640, 2673),
        ('Display • repeat change', 4658, 38812, 27640, 2376),
        ('Display • discount percentage', 69332, 28614, 27484, 6931),
        ('Display • discount detail', 68944, 35842, 28571, 2970),
        ('Display • discount change', 69022, 38812, 28106, 2376),
        ('Display • on-time percentage', 42935, 39703, 15916, 5941),
        ('Display • late shipments', 36879, 45545, 28183, 2673),
        ('Display • on-time change', 37112, 48911, 27562, 2475),
        ('Display • weekly profit', 16227, 62475, 20652, 6238),
        ('Display • profit change', 16615, 68911, 19876, 2475),
        ('Display • Furniture', 5901, 61485, 10093, 2772),
        ('Display • Office Supplies', 5901, 69208, 10093, 2772),
        ('Display • Technology', 39286, 61485, 10093, 2772),
        ('Display • October profit', 39053, 69208, 8463, 2772),
        ('Display • returns percentage', 64363, 62475, 20419, 6238),
        ('Display • return detail', 62189, 68911, 24689, 2574),
        ('Display • closed', 54270, 61386, 6677, 2871),
        ('Display • opened', 54270, 69109, 6677, 2871),
        ('Display • still open', 90761, 61386, 4969, 2871),
        ('Display • overdue', 90761, 69109, 4969, 2871),
        ('Display • East', 4425, 92673, 16382, 2871),
        ('Display • Central', 23525, 92475, 16693, 3069),
        ('Display • West', 43168, 92673, 16382, 2871),
        ('Display • South', 62578, 92673, 16382, 2871),
        ('Display • North', 81988, 92673, 16382, 2871),
        ('Display • repeat legend', 4969, 47228, 12422, 2475),
        ('Display • new legend', 19410, 47228, 12733, 2475),
        ('Display • loss legend', 69488, 47228, 13975, 2475),
        ('Display • flag legend', 82453, 47228, 14208, 2475),
    ],
}

DASHBOARDS = [("Control Room - Native Charts", "native"), ("Control Room", "polished")]   # native = live charts, polished = charts baked into the image

def build():
    wb = ET.Element("workbook", {"original-version": VER, "source-build": "10.5.0 (10500.17.1130.2008)", "source-platform": "win", "version": VER,
                                  "xmlns:user": "http://www.tableausoftware.com/xml/user"})
    pr = ET.SubElement(wb, "preferences")
    ET.SubElement(pr, "preference", {"name": "ui.encoding.shelf.height", "value": "24"}); ET.SubElement(pr, "preference", {"name": "ui.shelf.height", "value": "26"})
    wses = [worksheet_el(dss[sp["ds"]], sp) for sp in sheets]          # fills ds.palettes
    d = ET.SubElement(wb, "datasources")
    for ds in dss.values(): d.append(datasource_el(ds))
    w = ET.SubElement(wb, "worksheets")
    for el in wses: w.append(el)
    refs = [(dss[k].caption, dss[k].name) for k in ("ord", "gauge", "ret")]
    db = ET.SubElement(wb, "dashboards"); used = {}
    for name, key in DASHBOARDS:
        dash, used[name] = dashboard_el(name, LAYOUTS[name], refs, W, H, "Image/" + IMAGES[key]); db.append(dash)
    win = ET.SubElement(wb, "windows", {"source-height": "30"})
    for sp in sheets: win.append(window_ws(sp["name"]))
    for name, _ in DASHBOARDS: win.append(window_db(name, used[name]))
    ET.indent(wb, space="  ")
    xml = "<?xml version='1.0' encoding='utf-8' ?>\n\n" + ET.tostring(wb, encoding="unicode") + "\n"
    return re.sub(r"#[0-9A-Fa-f]{6,8}\b", lambda m: m.group(0).lower(), xml)      # Tableau's schema accepts lowercase hex only

if __name__ == "__main__":
    xml = build(); open(OUT_TWB, "w", encoding="utf-8").write(xml)
    with zipfile.ZipFile(OUT_TWBX, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(OUT_TWB, os.path.basename(OUT_TWB))
        for f in ["superstore_india_orders.csv", "returns.csv", "gauge_points.csv"]: z.write(os.path.join(DATA, f), "Data/" + f)
        for f in IMAGES.values(): z.write(os.path.join("assets", f), "Image/" + f)
    os.remove(OUT_TWB)
    print("built", OUT_TWBX, len(xml), "bytes XML;", len(sheets), "worksheets;", len(DASHBOARDS), "dashboards")
