# KadaiMate

KadaiMate is a local-first inventory, billing and customer ledger application for kirana shops.

## Features

- Dashboard with sales, revenue, credit and low-stock summaries
- Product catalogue with search, categories and reorder thresholds
- Cash, UPI and credit billing with atomic stock updates
- Customer ledger for credit and payment entries
- Date-filtered sales reports with daily trends, payment breakdowns and CSV export
- Searchable customer list and downloadable SQLite backups
- Low-stock alerts and suggested reorder quantities
- Simulated WhatsApp-style sales assistant
- Persistent SQLite storage

KadaiMate is a demonstration application, not a tax or accounting system.

## Requirements

- Python 3.11 or 3.12
- Streamlit
- SQLite
- NumPy
- Pandas
- Plotly

The requirements use the current supported major releases of Streamlit, pandas and Plotly.

Install dependencies:

```powershell
python -m pip install -r requirements.txt
```

## Run

```powershell
streamlit run app.py
```

The application uses `data/kadaimate.db` and creates it automatically.

## Test

```powershell
python -m unittest discover -s tests -v
```

The WhatsApp assistant is simulated and is not connected to a WhatsApp or Meta API.
