"""Synthetic 'Superstore India' retail dataset (fictional, INR). Seeded and reproducible.
Mirrors the structure of Tableau's Superstore (orders, customers, products, ship modes, returns) with
Indian regions, states and cities. AS_OF is the data cut-off (Mon 30 Nov 2026, 08:00)."""
import numpy as np, pandas as pd, math, os

rng = np.random.default_rng(2026)
OUT = "data"; os.makedirs(OUT, exist_ok=True)
START, END = pd.Timestamp("2024-01-01"), pd.Timestamp("2026-11-29")   # last full day of data
AS_OF = END

# ---------------------------------------------------------------- geography
GEO = {  # region -> {state: [cities]}, region weight
 "West":    ({"Maharashtra": ["Mumbai", "Pune", "Nagpur", "Nashik"], "Gujarat": ["Ahmedabad", "Surat", "Vadodara"], "Goa": ["Panaji"]}, 0.28),
 "South":   ({"Karnataka": ["Bengaluru", "Mysuru"], "Tamil Nadu": ["Chennai", "Coimbatore", "Madurai"], "Kerala": ["Kochi", "Thiruvananthapuram"],
              "Telangana": ["Hyderabad"], "Andhra Pradesh": ["Visakhapatnam", "Vijayawada"]}, 0.27),
 "North":   ({"Delhi": ["New Delhi"], "Haryana": ["Gurugram", "Faridabad"], "Punjab": ["Ludhiana", "Amritsar"],
              "Uttar Pradesh": ["Lucknow", "Noida", "Kanpur"], "Rajasthan": ["Jaipur", "Jodhpur"], "Uttarakhand": ["Dehradun"]}, 0.25),
 "East":    ({"West Bengal": ["Kolkata", "Siliguri"], "Odisha": ["Bhubaneswar"], "Bihar": ["Patna"], "Jharkhand": ["Ranchi"], "Assam": ["Guwahati"]}, 0.13),
 "Central": ({"Madhya Pradesh": ["Indore", "Bhopal"], "Chhattisgarh": ["Raipur"]}, 0.07),
}
state_w = {"Maharashtra": 5, "Gujarat": 3, "Goa": 0.5, "Karnataka": 4, "Tamil Nadu": 4, "Kerala": 1.6, "Telangana": 2.5, "Andhra Pradesh": 1.8,
           "Delhi": 3.5, "Haryana": 1.8, "Punjab": 1.2, "Uttar Pradesh": 2.8, "Rajasthan": 1.4, "Uttarakhand": 0.5,
           "West Bengal": 2.4, "Odisha": 0.9, "Bihar": 0.8, "Jharkhand": 0.6, "Assam": 0.6, "Madhya Pradesh": 1.5, "Chhattisgarh": 0.8}
regions = list(GEO)
reg_p = np.array([GEO[r][1] for r in regions]); reg_p /= reg_p.sum()
loc = {}  # region -> list of (state, city, weight)
for r, (sts, _) in GEO.items():
    lst = [(s, c, state_w[s] / len(cs)) for s, cs in sts.items() for c in cs]
    loc[r] = lst

# ---------------------------------------------------------------- products: (category, sub, price_lo, price_hi, base_margin, brands, noun)
CAT = [
 ("Furniture", "Bookcases", 8000, 25000, 0.12, ["Godrej Interio", "Nilkamal", "Durian"], "Bookcase"),
 ("Furniture", "Chairs", 4000, 20000, 0.15, ["Featherlite", "Godrej Interio", "Nilkamal"], "Chair"),
 ("Furniture", "Tables", 10000, 40000, 0.06, ["Durian", "Godrej Interio", "Evok"], "Table"),
 ("Furniture", "Furnishings", 500, 4000, 0.22, ["Home Centre", "Welspun", "Urban Ladder"], "Furnishing Set"),
 ("Office Supplies", "Binders", 150, 900, 0.30, ["Kangaro", "Solo", "Camlin"], "Binder"),
 ("Office Supplies", "Paper", 200, 1500, 0.36, ["JK Paper", "ITC Classmate", "Navneet"], "Paper Ream"),
 ("Office Supplies", "Storage", 800, 6000, 0.18, ["Godrej", "Nilkamal", "Supreme"], "Storage Unit"),
 ("Office Supplies", "Art", 100, 1000, 0.30, ["Camlin", "Faber-Castell", "Doms"], "Art Set"),
 ("Office Supplies", "Appliances", 1500, 15000, 0.20, ["Havells", "Bajaj", "Philips"], "Appliance"),
 ("Office Supplies", "Supplies", 300, 3000, 0.08, ["Kangaro", "Linc", "Cello"], "Supply Pack"),
 ("Technology", "Phones", 8000, 60000, 0.14, ["Samsung", "OnePlus", "Xiaomi", "Realme"], "Phone"),
 ("Technology", "Accessories", 500, 6000, 0.25, ["boAt", "Logitech", "Zebronics"], "Accessory"),
 ("Technology", "Machines", 15000, 90000, 0.10, ["HP", "Epson", "Canon"], "Machine"),
 ("Technology", "Copiers", 30000, 150000, 0.26, ["Canon", "Ricoh", "Xerox"], "Copier"),
]
prods = []
pid = 1
for cat, sub, lo, hi, m, brands, noun in CAT:
    for k in range(9):
        price = float(np.exp(rng.uniform(np.log(lo), np.log(hi))))
        prods.append(dict(product_id=f"PR-{pid:04d}", category=cat, sub_category=sub,
                          product_name=f"{brands[k % len(brands)]} {noun} {chr(65 + k)}{int(rng.integers(10, 99))}",
                          price=round(price, -1 if price > 500 else 0), margin=m))
        pid += 1
prods = pd.DataFrame(prods)
sub_w = {"Bookcases": 2, "Chairs": 4, "Tables": 3, "Furnishings": 6, "Binders": 8, "Paper": 9, "Storage": 5, "Art": 6, "Appliances": 3,
         "Supplies": 3, "Phones": 4, "Accessories": 8, "Machines": 2, "Copiers": 1}
prods["w"] = prods.sub_category.map(sub_w) / prods.groupby("sub_category").sub_category.transform("count")
prods["w"] /= prods.w.sum()

# ---------------------------------------------------------------- customers (created lazily)
FIRST = "Aarav Vivaan Aditya Arjun Rohan Ishaan Kabir Karan Rahul Siddharth Priya Ananya Diya Kavya Meera Neha Pooja Riya Sneha Tanvi Aisha Farhan Imran Zoya Harpreet Gurpreet Lakshmi Venkat Suresh Ramesh Deepa Anjali Nikhil Varun Manish Sunita Rekha Amit Sanjay Vikram".split()
LAST = "Sharma Verma Gupta Singh Kumar Patel Shah Mehta Iyer Nair Reddy Rao Das Banerjee Chatterjee Mukherjee Khan Ansari Joshi Kulkarni Deshmukh Pillai Menon Naidu Gill Kaur Bose Sen Mishra Tiwari Yadav Chauhan Jain Agarwal Malhotra Kapoor".split()
customers = []          # dicts
by_region = {r: [] for r in regions}   # indices of active customers
order_counts = []

def new_customer(region):
    st, city, _ = loc[region][rng.choice(len(loc[region]), p=np.array([x[2] for x in loc[region]]) / sum(x[2] for x in loc[region]))]
    i = len(customers)
    customers.append(dict(customer_id=f"CU-{i + 1:05d}", customer_name=f"{rng.choice(FIRST)} {rng.choice(LAST)}",
                          segment=str(rng.choice(["Consumer", "Corporate", "Home Office"], p=[0.52, 0.30, 0.18])),
                          region=region, state=st, city=city))
    order_counts.append(0); by_region[region].append(i)
    return i

SHIP = {"Same Day": (1, 0.6, 0.5), "First Class": (3, 2.1, 0.9), "Second Class": (5, 3.6, 1.1), "Standard Class": (7, 5.2, 1.3)}  # promise, mean lag, sd
ship_names = list(SHIP); ship_p = [0.07, 0.15, 0.20, 0.58]
reg_shift = {"North": 0.0, "South": -0.05, "West": -0.1, "East": 0.25, "Central": 0.30}
DISC = np.array([0, .05, .10, .15, .20, .30, .40, .50])
DISC_P = np.array([.46, .12, .14, .08, .11, .05, .025, .015])

def festive(d):  # Diwali / festive uplift
    return 1.35 if (d.month == 10 and d.day >= 15) or (d.month == 11 and d.day <= 14) else 1.0

rows, oid = [], 0
days = pd.date_range(START, END)
for d in days:
    t = (d - START).days / 365.25
    lam = (20 + 9 * t) * festive(d) * (0.85 if d.dayofweek == 6 else 1.0) * (1.08 if d.month in (3, 12) else 1.0)
    n_orders = rng.poisson(lam / 2.1)
    for _ in range(n_orders):
        r = regions[rng.choice(5, p=reg_p)]
        p_rep = 0.55 + 0.10 * min(t, 2.5) / 2.5
        if by_region[r] and rng.random() < p_rep:
            pool = by_region[r]
            w = np.array([order_counts[i] + 1.0 for i in pool]); ci = pool[rng.choice(len(pool), p=w / w.sum())]; repeat = True
        else:
            ci = new_customer(r); repeat = False
        order_counts[ci] += 1
        c = customers[ci]; oid += 1
        order_id = f"IN-{d.year}-{oid:06d}"
        mode = ship_names[rng.choice(4, p=ship_p)]
        promise, mu, sd = SHIP[mode]
        shift = reg_shift[r] + (0.5 if (r == "East" and d >= pd.Timestamp("2026-11-12")) else 0.0)
        lag = int(np.clip(round(rng.normal(mu + shift, sd)), 0, 12))
        ship_date = d + pd.Timedelta(days=lag)
        for _l in range(int(rng.choice([1, 2, 3, 4], p=[0.40, 0.32, 0.20, 0.08]))):
            pr = prods.iloc[rng.choice(len(prods), p=prods.w.values)]
            hi_ticket = pr.price > 15000
            qty = int(rng.choice([1, 2, 3], p=[0.7, 0.2, 0.1])) if hi_ticket else int(rng.choice([1, 2, 3, 4, 5, 6], p=[0.28, 0.26, 0.20, 0.12, 0.08, 0.06]))
            dp = DISC_P.copy()
            if festive(d) > 1: dp = dp * np.array([0.8, 1, 1.1, 1.2, 1.3, 1.5, 1.5, 1.5])
            if c["region"] == "Central" and d >= pd.Timestamp("2026-11-12"):   # story: Central over-discounting
                dp = dp * np.array([0.5, 0.6, 0.7, 0.9, 1.5, 4.0, 4.5, 4.5])
            dp /= dp.sum(); disc = float(DISC[rng.choice(len(DISC), p=dp)])
            sales = pr.price * qty * (1 - disc)
            margin = pr.margin - 0.65 * disc + rng.normal(0, 0.04)
            rows.append(dict(row_id=len(rows) + 1, order_id=order_id, order_date=d.date(), ship_date=ship_date.date() if ship_date <= AS_OF else None,
                             ship_mode=mode, customer_id=c["customer_id"], customer_name=c["customer_name"], segment=c["segment"],
                             country="India", region=r, state=c["state"], city=c["city"], product_id=pr.product_id, category=pr.category,
                             sub_category=pr.sub_category, product_name=pr.product_name, sales=round(sales, 2), quantity=qty,
                             discount=disc, profit=round(sales * margin, 2), is_repeat_customer="Repeat" if repeat else "New"))
orders = pd.DataFrame(rows)
orders.to_csv(f"{OUT}/superstore_india_orders.csv", index=False)
print("orders:", len(orders), "order ids:", orders.order_id.nunique(), "customers:", orders.customer_id.nunique())

# ---------------------------------------------------------------- returns (order level)
o = orders[orders.ship_date.notna()].drop_duplicates("order_id")[["order_id", "ship_date", "region"]].copy()
o["ship_date"] = pd.to_datetime(o.ship_date)
sel = o[rng.random(len(o)) < 0.085].copy()
reasons = ["Damaged in transit", "Wrong item", "Not as described", "Changed mind", "Late delivery"]
ret = []
for i, r in enumerate(sel.itertuples(), 1):
    opened = r.ship_date + pd.Timedelta(days=int(rng.integers(2, 13)))
    if opened > AS_OF: continue
    mean = 4.8 + (5.5 if (r.region == "Central" and opened >= pd.Timestamp("2026-11-10")) else 0.0)
    closed = opened + pd.Timedelta(days=int(np.clip(round(rng.normal(mean, 2.2)), 1, 20)))
    ret.append(dict(return_id=f"RT-{i:05d}", order_id=r.order_id, region=r.region, return_opened=opened.date(),
                    return_closed=closed.date() if closed <= AS_OF else None, promised_days=7, reason=str(rng.choice(reasons))))
returns = pd.DataFrame(ret); returns.to_csv(f"{OUT}/returns.csv", index=False)
print("returns:", len(returns))

# ---------------------------------------------------------------- gauge scaffold (weekly on-time %, semicircle geometry)
PROMISE = {k: v[0] for k, v in SHIP.items()}
s = orders[orders.ship_date.notna()].copy()
s["ship_date"] = pd.to_datetime(s.ship_date); s["order_date"] = pd.to_datetime(s.order_date)
s["on_time"] = (s.ship_date - s.order_date).dt.days <= s.ship_mode.map(PROMISE)
s["week_start"] = s.ship_date - pd.to_timedelta(s.ship_date.dt.dayofweek, unit="D")
wk = s.groupby("week_start").agg(lines=("on_time", "size"), on_time=("on_time", "mean")).reset_index()
wk = wk[wk.week_start <= pd.Timestamp("2026-11-23")]
GMIN, GMAX, TARGET = 0.85, 1.00, 0.95
g = []
for w in wk.itertuples():
    f = float(np.clip((round(w.on_time, 4) - GMIN) / (GMAX - GMIN), 0, 1))
    def pt(frac, rad=1.0):
        ang = math.pi * (1 - frac); return round(rad * math.cos(ang), 6), round(rad * math.sin(ang), 6)
    for k in range(0, 181):
        x, y = pt(k / 180); g.append((w.week_start.date(), "Track", k + 1, x, y, round(w.on_time, 4)))
    for k in range(0, 181):                       # value arc: always 181 points, resampled from the start to the value
        x, y = pt(f * k / 180); g.append((w.week_start.date(), "Value", k + 1, x, y, round(w.on_time, 4)))
    ft = (TARGET - GMIN) / (GMAX - GMIN)
    for j, rad in enumerate((0.91, 1.09), 1):      # target tick
        x, y = pt(ft, rad); g.append((w.week_start.date(), "Target", j, x, y, round(w.on_time, 4)))
gp = pd.DataFrame(g, columns=["week_start", "element", "point_order", "x", "y", "on_time_pct"])
gp.to_csv(f"{OUT}/gauge_points.csv", index=False)
print("gauge rows:", len(gp), "weeks:", gp.week_start.nunique())
