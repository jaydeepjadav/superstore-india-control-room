"""Renders images/preview_control_room.png (the target look, from the real data) and kpi_snapshot.json
(every number shown; build_twbx.py reads it to colour the Display sheets, tests/ check it against the CSVs)."""
import json, os, math
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle, Circle
from matplotlib.font_manager import FontProperties as FP

W_, H_ = 1288, 1010
BG, CARD, INK, GREY, MUTE, TRACK, ACCENT, LINE = "#F3F3F4", "#FFFFFF", "#111111", "#6B6B6F", "#9A9AA0", "#E3E3E5", "#C9184A", "#CFCFD2"
FD = "/usr/share/fonts/opentype/inter/"
LIGHT, REG, MED = FP(fname=FD + "Inter-Light.otf"), FP(fname=FD + "Inter-Regular.otf"), FP(fname=FD + "Inter-Medium.otf")
SYM = FP(family="DejaVu Sans")

CARDS = {  # x0, y0, x1, y1 (px) measured from the reference screenshot
 "repeat": (42, 229, 436, 531), "ontime": (458, 229, 852, 531), "unusual": (873, 229, 1268, 531),
 "profit": (42, 553, 644, 872), "returns": (665, 553, 1268, 872),
 "r1": (42, 888, 270, 974), "r2": (292, 888, 520, 974), "r3": (541, 888, 769, 974), "r4": (791, 888, 1019, 974), "r5": (1041, 888, 1268, 974)}
RADIUS = 22

# ------------------------------------------------------------------ data
o = pd.read_csv("data/superstore_india_orders.csv", parse_dates=["order_date", "ship_date"])
r = pd.read_csv("data/returns.csv", parse_dates=["return_opened", "return_closed"])
PROMISE = {"Same Day": 1, "First Class": 3, "Second Class": 5, "Standard Class": 7}
o["late"] = (o.ship_date - o.order_date).dt.days > o.ship_mode.map(PROMISE)
wkf = lambda d: d - pd.to_timedelta(d.dt.dayofweek, unit="D")
o["wo"], o["ws"] = wkf(o.order_date), wkf(o.ship_date)
W0, P0 = pd.Timestamp("2026-11-23"), pd.Timestamp("2026-11-16"); W1 = W0 + pd.Timedelta(days=6)
THR = dict(ontime=0.88, margin=0.05, flags=6, min_lines=15)

def week_stats(w):
    a, s = o[o.wo == w], o[o.ws == w]
    fl = a[a.discount >= 0.30]; conf = fl[fl.profit < 0]
    out = dict(sales=a.sales.sum(), profit=a.profit.sum(), margin=a.profit.sum() / a.sales.sum(),
               repeat_sales=a[a.is_repeat_customer == "Repeat"].sales.sum(), new_sales=a[a.is_repeat_customer == "New"].sales.sum(),
               avg_disc=a.discount.mean(), flagged=len(fl), confirmed=len(conf),
               shipped=len(s), late=int(s.late.sum()), ontime=1 - s.late.mean(),
               east_late_share=(s[s.late].region == "East").mean() if s.late.sum() else 0.0,
               cat={k: v for k, v in a.groupby("category").profit.sum().items()})
    out["repeat_share"] = out["repeat_sales"] / out["sales"]
    return out
T, L = week_stats(W0), week_stats(P0)

# returns (week view at W1)
opened = r[(r.return_opened >= W0) & (r.return_opened <= W1)]
closed = r[(r.return_closed >= W0) & (r.return_closed <= W1)]
closed_on = int(((closed.return_closed - closed.return_opened).dt.days <= closed.promised_days).sum())
open_end = r[(r.return_opened <= W1) & (r.return_closed.isna() | (r.return_closed > W1))]
overdue = int(((W1 - open_end.return_opened).dt.days > open_end.promised_days).sum())
RET = dict(opened=len(opened), closed=len(closed), closed_on=closed_on, pct=closed_on / max(len(closed), 1), still_open=len(open_end), overdue=overdue)
oct_profit = o[(o.order_date >= "2026-10-01") & (o.order_date < "2026-11-01")].profit.sum()

# region cards
rows = []
for reg in ["North", "South", "East", "West", "Central"]:
    a, s = o[(o.wo == W0) & (o.region == reg)], o[(o.ws == W0) & (o.region == reg)]
    fl = a[a.discount >= 0.30]; conf = int((fl.profit < 0).sum())
    ot = 1 - s.late.mean() if len(s) else np.nan
    margin = a.profit.sum() / a.sales.sum() if len(a) else np.nan
    trig = []
    if len(s) >= THR["min_lines"] and ot < THR["ontime"]: trig.append("on-time")
    if margin < THR["margin"]: trig.append("margin")
    if conf >= THR["flags"]: trig.append("flags")
    rows.append(dict(region=reg, flags=conf, ontime=ot, margin=margin, profit=a.profit.sum(), sales=a.sales.sum(), triggers=trig, lines_shipped=len(s)))
reg = pd.DataFrame(rows)
reg["need"] = reg.triggers.str.len() > 0
reg = reg.sort_values(["need", "profit"], ascending=[False, False]).reset_index(drop=True)
n_need = int(reg.need.sum())

# strips
days = pd.date_range(W1 - pd.Timedelta(days=111), W1)
dprofit = o.groupby("order_date").profit.sum().reindex(days).fillna(0)
rc = r.dropna(subset=["return_closed"]).copy(); rc["late"] = (rc.return_closed - rc.return_opened).dt.days > rc.promised_days
dret = rc.groupby("return_closed").size().reindex(days).fillna(0); dlate = rc[rc.late].groupby("return_closed").size().reindex(days).fillna(0)

lakh = lambda v, d=1: f"₹{v/1e5:,.{d}f} L"
snap = dict(week=f"{W0:%d}–{W1:%d %b %Y}", sales=T["sales"], sales_prev=L["sales"], profit=T["profit"], profit_prev=L["profit"], margin=T["margin"],
            repeat_share=T["repeat_share"], repeat_prev=L["repeat_share"], avg_disc=T["avg_disc"], avg_disc_prev=L["avg_disc"], flagged=T["flagged"],
            confirmed=T["confirmed"], ontime=T["ontime"], ontime_prev=L["ontime"], late=T["late"], shipped=T["shipped"], east_late_share=T["east_late_share"],
            cat=T["cat"], oct_profit=oct_profit, returns=RET, regions=reg.drop(columns=["triggers"]).assign(triggers=reg.triggers.apply(lambda x: ",".join(x))).to_dict("records"), n_need=n_need)
json.dump(snap, open("kpi_snapshot.json", "w"), indent=1, default=float)

# ------------------------------------------------------------------ drawing helpers
fig = plt.figure(figsize=(W_ / 100, H_ / 100), dpi=100); fig.patch.set_facecolor(BG)
ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W_); ax.set_ylim(H_, 0); ax.axis("off")
pt = lambda px: px * 0.72
def txt(x, y, s, size=18, fp=REG, color=INK, ha="left", va="center", **kw):
    return ax.text(x, y, s, fontproperties=fp, fontsize=pt(size), color=color, ha=ha, va=va, **kw)
def sym(x, y, s, size=17, color=INK, ha="left"): return ax.text(x, y, s, fontproperties=SYM, fontsize=pt(size), color=color, ha=ha, va="center")
def rrect(x0, y0, x1, y1, fc, rad=RADIUS, z=1):
    ax.add_patch(FancyBboxPatch((x0 + rad, y0 + rad), x1 - x0 - 2 * rad, y1 - y0 - 2 * rad, boxstyle=f"round,pad={rad},rounding_size={rad}", fc=fc, ec="none", zorder=z))
def pill(x0, y0, x1, y1, fc, z=2):
    h = y1 - y0; rrect(x0, y0, x1, y1, fc, rad=h / 2, z=z)
def delta(x, y, cur, prev, unit, bad_when_up=False, ha="center", pts=True, size=16):
    d = cur - prev; up = d >= 0
    bad = (up and bad_when_up) or ((not up) and not bad_when_up)
    col = ACCENT if bad else GREY
    s = f"{abs(d)*100:.1f} pts vs last wk" if pts else f"{unit(abs(d))} vs last wk"
    sym(x - (0 if ha == "left" else 0), y, "▲" if up else "▼", size=size - 3, color=col, ha="left") if False else None
    full = ("▲ " if up else "▼ ") + s
    txt(x, y, full, size=size, color=col, ha=ha)
def title_row(x, y, icon, q): sym(x, y, icon, 17); txt(x + 22, y, q, 19, REG, INK)

# header
txt(48, 17, f"All 5 regions · week {W0:%d}–{W1:%d %b %Y}", 19, REG, GREY)
txt(46, 83, "Control Room", 82, LIGHT, INK)
_h = ax.text(48, 156, f"{n_need} of 5 regions", fontproperties=REG, fontsize=pt(27), color=ACCENT, ha="left", va="center")
fig.canvas.draw(); _bb = _h.get_window_extent(fig.canvas.get_renderer())
txt(_bb.x1 + 10, 156, "need you this week.", 27, LIGHT, INK)
ax.add_patch(Circle((47, 193), 3.2, color=GREY)); txt(58, 193, "Data as of Mon 30 Nov, 08:00 · reconciled to source", 17, REG, GREY)

for k, (x0, y0, x1, y1) in CARDS.items(): rrect(x0, y0, x1, y1, CARD)

# card 1: repeat
x0, y0, x1, y1 = CARDS["repeat"]; cx = (x0 + x1) / 2
title_row(x0 + 28, y0 + 39, "◆", "How much is repeat business?")
txt(cx, y0 + 94, f"{T['repeat_share']*100:.1f}%", 58, LIGHT, INK, ha="center")
txt(cx, y0 + 148, f"{lakh(T['repeat_sales'])} repeat · {lakh(T['new_sales'])} new", 18, REG, GREY, ha="center")
delta(cx, y0 + 173, T["repeat_share"], L["repeat_share"], None, bad_when_up=False)
pill(x0 + 17, y0 + 205, x1 - 18, y0 + 237, TRACK); pill(x0 + 17, y0 + 205, x0 + 17 + (x1 - x0 - 35) * T["repeat_share"], y0 + 237, INK, z=3)
txt(x0 + 22, y0 + 261, f"{T['repeat_share']*100:.1f}% repeat", 17, REG, GREY); txt(x1 - 22, y0 + 261, f"{(1-T['repeat_share'])*100:.1f}% new", 17, REG, GREY, ha="right")

# card 2: gauge
x0, y0, x1, y1 = CARDS["ontime"]; cx = (x0 + x1) / 2
title_row(x0 + 28, y0 + 39, "▤", "Did orders ship on time?")
gc, gcy, R = cx, y0 + 199, 123
ang = np.linspace(math.pi, 0, 181)
ax.plot(gc + R * np.cos(ang), gcy - R * np.sin(ang), color=TRACK, lw=pt(6), solid_capstyle="round", zorder=3)
f = float(np.clip((T["ontime"] - 0.85) / 0.15, 0, 1)); a2 = np.linspace(math.pi, math.pi * (1 - f), max(int(181 * f), 2))
ax.plot(gc + R * np.cos(a2), gcy - R * np.sin(a2), color=INK, lw=pt(6), solid_capstyle="round", zorder=4)
ax.add_patch(Circle((gc + R * math.cos(math.pi * (1 - f)), gcy - R * math.sin(math.pi * (1 - f))), 9, color=INK, zorder=5))
ft = (0.95 - 0.85) / 0.15; ta = math.pi * (1 - ft)
ax.plot([gc + (R - 10) * math.cos(ta), gc + (R + 10) * math.cos(ta)], [gcy - (R - 10) * math.sin(ta), gcy - (R + 10) * math.sin(ta)], color=ACCENT, lw=pt(3), zorder=6)
txt(gc + (R + 24) * math.cos(ta) + 6, gcy - (R + 24) * math.sin(ta) - 2, "95%", 16, REG, GREY, ha="left")
txt(gc - R - 6, gcy + 22, "85%", 16, REG, GREY, ha="right"); txt(gc + R + 6, gcy + 22, "100%", 16, REG, GREY, ha="left")
txt(gc, gcy + 4, f"{T['ontime']*100:.1f}%", 58, LIGHT, INK, ha="center")
txt(cx, y0 + 244, f"{T['late']} lines shipped late · {T['east_late_share']*100:.0f}% were East's.", 17, REG, GREY, ha="center")
delta(cx, y0 + 276, T["ontime"], L["ontime"], None, bad_when_up=False)

# card 3: unusual
x0, y0, x1, y1 = CARDS["unusual"]; cx = (x0 + x1) / 2
title_row(x0 + 28, y0 + 39, "○", "Is anything unusual?")
txt(cx, y0 + 94, f"{T['avg_disc']*100:.1f}%", 58, LIGHT, INK, ha="center")
txt(cx, y0 + 148, f"avg discount · {T['flagged']} flagged, {T['confirmed']} loss-making", 17, REG, GREY, ha="center")
delta(cx, y0 + 173, T["avg_disc"], L["avg_disc"], None, bad_when_up=True)
frac = T["confirmed"] / T["flagged"]
pill(x0 + 17, y0 + 205, x1 - 18, y0 + 237, TRACK); pill(x0 + 17, y0 + 205, x0 + 17 + (x1 - x0 - 35) * frac, y0 + 237, INK, z=3)
txt(x0 + 22, y0 + 261, f"{T['confirmed']} loss-making", 17, REG, GREY); txt(x1 - 22, y0 + 261, f"{T['flagged']-T['confirmed']} false alarms", 17, REG, GREY, ha="right")

def strip(x0, x1, ybase, hmax, vals, dates, hi_mask, late=None, med=True):
    n = len(vals); step = (x1 - x0) / n; vmax = max(vals.max(), 1)
    for i, v in enumerate(vals):
        if v <= 0 and (late is None or late[i] <= 0): continue
        h = hmax * v / vmax
        col = INK if hi_mask[i] else LINE
        ax.add_patch(Rectangle((x0 + i * step + step * 0.18, ybase - h), step * 0.64, h, fc=col, ec="none", zorder=3))
        if late is not None and late[i] > 0:
            hl = hmax * late[i] / vmax
            ax.add_patch(Rectangle((x0 + i * step + step * 0.18, ybase - hl), step * 0.64, hl, fc=ACCENT, ec="none", zorder=4))
    if med:
        m = np.median(vals[vals > 0]) if (vals > 0).any() else 0
        ax.plot([x0, x1], [ybase - hmax * m / vmax] * 2, color="#8C8C90", lw=pt(2.2), zorder=5)

# card 4: profit
x0, y0, x1, y1 = CARDS["profit"]; cx = (x0 + x1) / 2
title_row(x0 + 28, y0 + 39, "▦", "How much profit did we keep?")
txt(cx, y0 + 66, "Profit this week", 16, REG, GREY, ha="center")
txt(cx, y0 + 109, f"{lakh(T['profit'],2)}", 58, LIGHT, INK, ha="center")
dprof = T["profit"] - L["profit"]
txt(cx, y0 + 153, ("▲ " if dprof >= 0 else "▼ ") + f"{lakh(abs(dprof),2)} vs last wk", 16, REG, GREY if dprof >= 0 else ACCENT, ha="center")
for (lx, ly, val, lab, al) in [(x0 + 35, y0 + 81, T["cat"]["Furniture"], "Furniture", "left"), (x0 + 35, y0 + 159, T["cat"]["Office Supplies"], "Office Supplies", "left"),
                               (x1 - 35, y0 + 81, T["cat"]["Technology"], "Technology", "right"), (x1 - 35, y0 + 159, oct_profit, "in October", "right")]:
    txt(lx, ly, lakh(val, 2) if lab != "in October" else lakh(val, 1), 20, REG, INK, ha=al); txt(lx, ly + 27, lab, 17, REG, GREY, ha=al)
vals = dprofit.values; hm = np.array([d >= W0 for d in days])
strip(x0 + 53, x1 - 54, y0 + 285, 70, vals, days, hm)
txt(x0 + 30, y0 + 301, f"{days[0]:%d %b}".lstrip("0"), 16, REG, GREY); txt(cx, y0 + 301, "daily · this week in black", 16, REG, GREY, ha="center")
txt(x1 - 30, y0 + 301, f"{days[-1]:%d %b}".lstrip("0"), 16, REG, GREY, ha="right")

# card 5: returns
x0, y0, x1, y1 = CARDS["returns"]; cx = (x0 + x1) / 2
title_row(x0 + 28, y0 + 39, "▣", "Are we closing returns on time?")
txt(cx, y0 + 66, "Closed within the promised time", 16, REG, GREY, ha="center")
txt(cx, y0 + 109, f"{RET['pct']*100:.0f}%", 58, LIGHT, INK, ha="center")
txt(cx, y0 + 153, f"{RET['closed_on']} of {RET['closed']} closed on time", 16, REG, GREY, ha="center")
for (lx, ly, val, lab, al, dot) in [(x0 + 35, y0 + 81, RET["closed"], "Closed", "left", False), (x0 + 35, y0 + 159, RET["opened"], "Opened", "left", False),
                                    (x1 - 35, y0 + 81, RET["still_open"], "Still open", "right", False), (x1 - 35, y0 + 159, RET["overdue"], "Overdue", "right", True)]:
    txt(lx, ly, str(val), 20, REG, INK, ha=al)
    if dot: ax.add_patch(Circle((lx - 38, ly + 1), 4.5, color=ACCENT))
    txt(lx, ly + 27, lab, 17, REG, GREY, ha=al)
strip(x0 + 53, x1 - 54, y0 + 285, 60, dret.values, days, np.array([d >= W0 for d in days]), late=dlate.values)
txt(x0 + 30, y0 + 301, f"{days[0]:%d %b}".lstrip("0"), 16, REG, GREY); txt(cx, y0 + 301, "returns closed per day · late ones in colour", 16, REG, GREY, ha="center")
txt(x1 - 30, y0 + 301, f"{days[-1]:%d %b}".lstrip("0"), 16, REG, GREY, ha="right")

# region cards
for i, rw in reg.iterrows():
    x0, y0, x1, y1 = CARDS[f"r{i+1}"]
    if rw.need: ax.add_patch(FancyBboxPatch((x0 + 4, y0 + 7), 3, y1 - y0 - 14, boxstyle="round,pad=0,rounding_size=1.5", fc=ACCENT, ec="none", zorder=4))
    txt(x0 + 20, y0 + 32, str(i + 1), 18, REG, MUTE); txt(x0 + 42, y0 + 32, rw.region, 19, MED, INK)
    if rw.need:
        reasons = []
        if "on-time" in rw.triggers: reasons.append(f"on-time {rw.ontime*100:.0f}%")
        if "margin" in rw.triggers: reasons.append(f"margin {rw.margin*100:.1f}%")
        if "flags" in rw.triggers: reasons.append(f"{rw['flags']} loss flags")
        sym(x0 + 20, y0 + 61, "●", 11, ACCENT); txt(x0 + 38, y0 + 61, " · ".join(reasons[:2]), 16, REG, ACCENT if False else GREY)
    else:
        sym(x0 + 20, y0 + 61, "✓", 15, GREY); txt(x0 + 38, y0 + 61, f"Clear · {lakh(rw.profit)} profit", 16, REG, GREY)

os.makedirs("images", exist_ok=True); fig.savefig("images/preview_control_room.png", dpi=100, facecolor=BG)
plt.close(fig)

print(json.dumps({k: (round(v, 3) if isinstance(v, float) else v) for k, v in snap.items() if k not in ("regions", "cat")}, indent=1, default=float))
print(reg[["region", "flags", "ontime", "margin", "profit", "triggers", "need"]].round(3).to_string())
