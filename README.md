# Superstore India: Control Room

Single-tone (crimson, black, grey) weekly operations dashboard for a fictional Indian retail chain, built for Tableau. Week shown: 23 to 29 Nov 2026.

![preview](images/preview_control_room.png)

## Run

```bash
pip install -r requirements.txt
python gen_india.py        # data/*.csv (seeded, synthetic, INR)
python make_preview.py     # images/preview + kpi_snapshot.json
python build_twbx.py       # tableau/Superstore_India_Control_Room.twbx
python -m unittest discover -s tests
```

Open the `.twbx` in Tableau Desktop (workbook format 10.5).

## Files

| Path | Purpose |
| --- | --- |
| `gen_india.py` | Orders, returns and gauge geometry |
| `make_preview.py` | Preview image and the KPI numbers behind it |
| `build_twbx.py` | Writes the workbook XML and packages data and images |
| `assets/` | Two 2576 x 2020 page backgrounds (rounded cards, titles, static labels) |
| `tests/` | Data, KPI, schema and formula checks |

## Workbook

- 52 sheets: 21 working sheets plus 31 `Display •` text sheets, one per number or label.
- **Control Room - Native Charts**: live gauge, bars and strips over `dashboard_background_native.png`.
- **Control Room**: same layout over `dashboard_background_polished.png`, where gauge, bars and strips are drawn into the image.

## Limits

- The week is fixed in the calculated fields (`TW0`/`TW1` in `build_twbx.py`).
- Text colours on `Display •` sheets are set at build time from `kpi_snapshot.json`. Rebuild after changing the data.
- The backgrounds are static images. The polished one shows this week's values.
- Data is synthetic.
