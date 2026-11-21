# Interactive Sales Dashboard

**A web dashboard that turns raw sales exports into live KPIs and charts — filter by date, region, product and channel, and download the result.**

Built for business owners who don't want to open Excel to know how the business is doing. Upload this month's files (any mix of Excel/CSV, any column names) and everything updates instantly.

![Dashboard screenshot](docs/dashboard.png)

## Features

- **Upload your own files** — or explore the built-in demo year
- **Automatic cleaning** — different column names, text prices like `"1,250 EGP"`, inconsistent spelling, duplicates and missing values are handled before anything is shown (see *Data cleaning summary* in the sidebar)
- **KPI cards** — revenue, orders, units, average order value, customers, each with **% change vs. the previous period**
- **Charts** — monthly revenue trend, channel split, revenue by product, region × month heatmap
- **Tables** — top 10 customers and a region summary with share bars
- **Filters** — date range, region, product, channel; every number reacts
- **Export** — download exactly what you filtered as an Excel file

## Run it

```bash
pip install -r requirements.txt
streamlit run app.py
```

Then open the link shown in the terminal (usually http://localhost:8501).

To regenerate the demo data: `python generate_sample_data.py --out data --months 12 --year 2025`

## Giving it to a client

The dashboard runs on the client's own computer: it opens in their browser at `localhost`, and their data never leaves their machine. Nothing is hosted online.

## Project structure

```
app.py                  the dashboard (layout, filters, charts)
cleaning.py             loading + cleaning logic, reusable on its own
generate_sample_data.py creates realistic messy demo files
data/                   12 months of demo sales exports
.streamlit/config.toml  colours and theme
```

## Tech

Python · Streamlit · Plotly · pandas

## Author

Mohamed Gohar — Python automation, dashboards and Excel reporting.

More projects: [mo-gohar.github.io](https://mo-gohar.github.io)
