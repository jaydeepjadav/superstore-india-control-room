"""Run from the project root:  python -m unittest discover -s tests -v
Checks the data, the KPI numbers, and the built workbook against the rules Tableau enforces on load."""
import ast, glob, json, os, re, struct, unittest, zipfile
import xml.etree.ElementTree as ET
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
TWBX = P("tableau", "Superstore_India_Control_Room.twbx")
W0, W1 = pd.Timestamp("2026-11-23"), pd.Timestamp("2026-11-29")
PROMISE = {"Same Day": 1, "First Class": 3, "Second Class": 5, "Standard Class": 7}
TOKENS = {"#111111", "#6b6b6f", "#c9184a", "#cfcfd2", "#e3e3e5", "#00000000"}
FONTS = {"Tableau Light", "Tableau Book", "Tableau Medium"}

orders = pd.read_csv(P("data", "superstore_india_orders.csv"), parse_dates=["order_date", "ship_date"])
returns = pd.read_csv(P("data", "returns.csv"), parse_dates=["return_opened", "return_closed"])
gauge = pd.read_csv(P("data", "gauge_points.csv"))
with open(P("kpi_snapshot.json")) as _f: snap = json.load(_f)


class TestData(unittest.TestCase):
    def test_keys_and_nulls(self):
        self.assertTrue(orders.row_id.is_unique)
        for c in ("order_id", "order_date", "region", "category", "sales", "profit", "discount", "is_repeat_customer"):
            self.assertEqual(orders[c].isna().sum(), 0, c)
        self.assertTrue(returns.return_id.is_unique)
        self.assertTrue(returns.order_id.isin(orders.order_id).all())

    def test_dates_and_ranges(self):
        shipped = orders.dropna(subset=["ship_date"])
        self.assertTrue((shipped.ship_date >= shipped.order_date).all())
        self.assertTrue(orders.discount.between(0, 1).all() and (orders.sales > 0).all())
        done = returns.dropna(subset=["return_closed"])
        self.assertTrue((done.return_closed >= done.return_opened).all())
        self.assertLessEqual(orders.order_date.max(), W1)

    def test_gauge_geometry(self):
        self.assertEqual(gauge.week_start.nunique(), 152)
        n = gauge.groupby(["week_start", "element"]).size().unstack()
        self.assertTrue((n.Track == 181).all() and (n.Value == 181).all() and (n.Target == 2).all())
        arc = gauge[gauge.element.isin(["Track", "Value"])]
        self.assertTrue(((arc.x ** 2 + arc.y ** 2) ** .5).sub(1).abs().max() < 1e-5)       # unit semicircle
        self.assertTrue((gauge.y >= 0).all())
        wk = gauge[(gauge.week_start == "2026-11-23") & (gauge.element == "Value")].sort_values("point_order")
        self.assertEqual((wk.point_order.tolist()), list(range(1, 182)))


class TestKPIs(unittest.TestCase):
    """Recompute the headline numbers from the CSVs, independent of make_preview.py."""
    def week(self, a, b): return orders[orders.order_date.between(a, b)]

    def test_week_numbers(self):
        w = self.week(W0, W1)
        self.assertAlmostEqual(w.profit.sum(), snap["profit"], 1)
        self.assertAlmostEqual(w[w.is_repeat_customer == "Repeat"].sales.sum() / w.sales.sum(), snap["repeat_share"], 6)
        self.assertAlmostEqual(w.discount.mean(), snap["avg_disc"], 6)
        flagged = w[w.discount >= 0.3]
        self.assertEqual((len(flagged), int((flagged.profit < 0).sum())), (snap["flagged"], snap["confirmed"]))

    def test_on_time(self):
        s = orders.dropna(subset=["ship_date"])
        s = s[s.ship_date.between(W0, W1)]
        late = ((s.ship_date - s.order_date).dt.days > s.ship_mode.map(PROMISE))
        self.assertEqual((int(late.sum()), len(s)), (snap["late"], snap["shipped"]))
        self.assertAlmostEqual(1 - late.mean(), snap["ontime"], 6)

    def test_returns(self):
        r = returns
        closed = r[r.return_closed.between(W0, W1)]
        on = ((closed.return_closed - closed.return_opened).dt.days <= closed.promised_days).sum()
        self.assertEqual((len(closed), int(on)), (snap["returns"]["closed"], snap["returns"]["closed_on"]))
        self.assertEqual(int(r.return_opened.between(W0, W1).sum()), snap["returns"]["opened"])
        still = r[(r.return_opened <= W1) & (r.return_closed.isna() | (r.return_closed > W1))]
        self.assertEqual(len(still), snap["returns"]["still_open"])
        self.assertEqual(int(((W1 - still.return_opened).dt.days > still.promised_days).sum()), snap["returns"]["overdue"])


class TestWorkbook(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.z = zipfile.ZipFile(TWBX)
        cls.xml = cls.z.read("Superstore_India_Control_Room.twb").decode("utf-8")
        cls.root = ET.fromstring(cls.xml.encode("utf-8"))                       # raises if not well-formed
        cls.sheets = {w.get("name"): w for w in cls.root.iter("worksheet")}

    def test_package(self):
        names = set(self.z.namelist())
        self.assertIsNone(self.z.testzip())
        for f in ("Data/superstore_india_orders.csv", "Data/returns.csv", "Data/gauge_points.csv",
                  "Image/dashboard_background_native.png", "Image/dashboard_background_polished.png"):
            self.assertIn(f, names)
        for f in ("Data/superstore_india_orders.csv", "Data/returns.csv", "Data/gauge_points.csv"):
            with open(P("data", os.path.basename(f)), "rb") as fh: self.assertEqual(self.z.read(f), fh.read(), f"{f} differs from data/")

    def test_schema_rules_from_tableau_errors(self):
        self.assertNotIn("simple-id", self.xml)
        for h in re.findall(r"#[0-9A-Za-z]{6,8}\b", self.xml):
            self.assertRegex(h, r"^#([0-9a-f]{6}|[0-9a-f]{8})$")             # lowercase hex only
        for z in self.root.iter("zone"):
            if z.get("type") == "text": self.assertEqual(len(z.findall("formatted-text")), 1)
        for d in self.root.iter("dashboard"):
            self.assertEqual([c.tag for c in d][:4], ["style", "size", "datasources", "zones"])

    def test_single_tone(self):
        self.assertLessEqual(set(re.findall(r"#[0-9a-f]{6,8}\b", self.xml)), TOKENS | {"#000000"})
        self.assertLessEqual({r.get("fontname") for r in self.root.iter("run") if r.get("fontname")}, FONTS)
        self.assertLessEqual({f.get("value") for f in self.root.iter("format") if f.get("attr") == "font-family"}, FONTS)

    def test_dashboards(self):
        self.assertEqual([d.get("name") for d in self.root.iter("dashboard")], ["Control Room - Native Charts", "Control Room"])
        for d in self.root.iter("dashboard"):
            ids = [z.get("id") for z in d.iter("zone")]
            self.assertEqual(len(ids), len(set(ids)))
            for z in d.iter("zone"):
                if z.get("name"):
                    self.assertIn(z.get("name"), self.sheets)
                    self.assertEqual(z.get("is-floating"), "true")
                if z.get("type") == "bitmap": self.assertIn(z.get("param"), self.z.namelist())
                for k in ("x", "y"): self.assertGreaterEqual(int(z.get(k)), 0)
                self.assertLessEqual(int(z.get("x")) + int(z.get("w")), 100000)
                self.assertLessEqual(int(z.get("y")) + int(z.get("h")), 100000)
            self.assertEqual(len([w for w in self.root.iter("window") if w.get("name") == d.get("name") and w.get("class") == "dashboard"]), 1)

    def test_backgrounds(self):
        for f in ("native", "polished"):
            b = self.z.read(f"Image/dashboard_background_{f}.png")
            w, h = struct.unpack(">II", b[16:24])
            self.assertEqual((w, h), (2576, 2020))                          # 2x of the 1288 x 1010 canvas

    def test_every_worksheet_is_complete(self):
        self.assertEqual(len(self.sheets), 52)
        ds = {d.get("name"): {c.get("name") for c in d.findall("column")} for d in self.root.find("datasources")}
        ds_cols = {d.get("name"): {c.get("name") for c in d.find("connection/relation/columns")} for d in self.root.find("datasources")}
        for name, w in self.sheets.items():
            dep = w.find("table/view/datasource-dependencies")
            known = ds[dep.get("datasource")]
            inst = {c.get("name") for c in dep.findall("column-instance")}
            for c in dep.findall("column"): self.assertIn(c.get("name"), known, f"{name}: {c.get('name')}")
            for ref in re.findall(r"\[(?:federated\.[^\]]+)\]\.\[([^\]]+)\]", ET.tostring(w, encoding="unicode").replace("&gt;", ">")):
                self.assertIn(f"[{ref}]", inst | {"[:Measure Names]"}, f"{name}: unresolved {ref}")
        for name, w in self.sheets.items():
            if name.startswith("Display"):
                runs = [r.text for r in w.iter("run")][-3:]
                self.assertEqual(runs[0] + runs[2], "<>")

    def test_calculations(self):
        for d in self.root.find("datasources"):
            names = {c.get("name") for c in d.findall("column")}
            src = {c.get("name") for c in d.find("connection/relation/columns")}
            for c in d.findall("column"):
                calc = c.find("calculation")
                if calc is None: continue
                f = re.sub(r'"[^"]*"', '""', calc.get("formula"))               # ignore text literals
                self.assertEqual(f.count("("), f.count(")"), c.get("name"))
                self.assertEqual(f.count("{"), f.count("}"), c.get("name"))
                self.assertEqual(calc.get("formula").count('"') % 2, 0, c.get("name"))
                self.assertEqual(len(re.findall(r"\b(?:IF|CASE)\b", f)), len(re.findall(r"\bEND\b", f)), c.get("name"))
                for ref in re.findall(r"\[([^\]]+)\]", f):
                    self.assertIn(f"[{ref}]", names | {f"[{s[1:-1]}]" for s in src}, f"{c.get('name')} uses unknown [{ref}]")

    def test_display_colours_follow_the_data(self):
        """Display sheets carry a fixed text colour; it must match what the data says this week."""
        colour = lambda n: self.sheets[n].find(".//customized-label/formatted-text/run").get("fontcolor")
        bad = lambda x: "#c9184a" if x else "#6b6b6f"
        self.assertEqual(colour("Display • repeat change"), bad(snap["repeat_share"] < snap["repeat_prev"]))
        self.assertEqual(colour("Display • on-time change"), bad(snap["ontime"] < snap["ontime_prev"]))
        self.assertEqual(colour("Display • discount change"), bad(snap["avg_disc"] > snap["avg_disc_prev"]))
        self.assertEqual(colour("Display • profit change"), bad(snap["profit"] < snap["profit_prev"]))
        for r in snap["regions"]: self.assertEqual(colour(f"Display • {r['region']}"), bad(r["need"]))


class TestPython(unittest.TestCase):
    def test_syntax_and_no_nested_same_quote_fstrings(self):
        for f in glob.glob(P("*.py")) + glob.glob(P("tests", "*.py")):
            with open(f, encoding="utf-8") as fh: src = fh.read()
            ast.parse(src, feature_version=(3, 8))
            for i, line in enumerate(src.splitlines(), 1):          # same-quote nesting only parses on 3.12+
                self.assertIsNone(re.search(r'f"[^"\n]*\{[^}"\n]*"[^"\n]*"[^}\n]*\}', line), f"{os.path.basename(f)}:{i}")


if __name__ == "__main__":
    unittest.main()
