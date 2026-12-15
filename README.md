# Coffee Haven – Omnichannel & Loyalty Business Intelligence Platform

An enterprise-grade data analytics and visualisation application built with Python, Pandas, NumPy, Plotly, and Streamlit. The platform integrates Coffee Haven's Point-of-Sale (POS), Online Ordering (Web & Mobile App), and Customer Loyalty datasets into a unified analytical warehouse with full data-quality auditing.

## Project Structure

```text
coffee-haven/
├── app.py                              # Streamlit entrypoint & Executive Overview (Page 1)
├── requirements.txt                    # Python dependencies
├── pytest.ini                          # Pytest configuration
├── README.md                           # Setup, architecture, and usage guide
├── .gitignore
├── .streamlit/
│   └── config.toml                     # Light enterprise theme configuration
├── assets/
│   └── logo.png                        # Application brand emblem
├── data/
│   ├── raw/                            # Immutable raw CSV exports (7 files)
│   ├── processed/                      # Generated cleaned & integrated CSV outputs
│   └── README.md
├── pages/
│   ├── 1_Sales_Analytics.py            # Page 2: Omnichannel Sales & Trend Analytics
│   ├── 2_Customer_Loyalty.py           # Page 3: Loyalty Behaviour & Tier Analytics
│   ├── 3_Product_Store_Performance.py  # Page 4: Product & Store Profitability
│   └── 4_Data_Quality.py               # Page 5: ETL Audit & Data Quality Transparency
├── src/
│   ├── config.py                       # Paths, schemas, and enterprise palette
│   ├── ingestion/
│   │   └── loader.py                   # Safe dynamic CSV loader
│   ├── preprocessing/
│   │   ├── validation.py               # Schema & referential integrity validation
│   │   ├── cleaning.py                 # Deduplication, orphan isolation & standardization
│   │   └── transformation.py           # Loyalty tiering, revenue & COGS enrichment
│   ├── integration/
│   │   └── integration.py              # Strict many-to-one omnichannel warehouse builder
│   ├── analytics/
│   │   ├── sales.py                    # KPIs, time series, channel & payment analytics
│   │   ├── customers.py                # Loyalty vs Non-Loyalty & repeat frequency analytics
│   │   └── profitability.py            # Margin, COGS, store ranking & loss-item audits
│   ├── visualization/
│   │   ├── theme.py                    # Consistent Plotly layout & empty-state figures
│   │   ├── sales_charts.py             # Integrated sales & store Plotly visualisations
│   │   └── loyalty_charts.py           # Loyalty behaviour & tier Plotly visualisations
│   └── utils/
│       ├── helpers.py                  # Logging & safe numeric/currency formatters
│       └── ui.py                       # Cached loader, sidebar filters & KPI components
├── docs/                               # Screenshots, Word report (.docx), PowerPoint (.pptx)
└── tests/
    ├── test_cleaning.py
    ├── test_integration.py
    └── test_analytics.py
```

## Setup & Installation

1. **Create and activate a virtual environment (recommended):**
   ```bash
   python -m venv .venv
   # Windows PowerShell:
   .venv\Scripts\Activate.ps1
   # macOS/Linux:
   source .venv/bin/activate
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Verify raw data files:**
   Keep the seven source CSVs in this project folder's `data/raw/` directory:
   - `loyalty_members_2000.csv`
   - `loyalty_points_activity_2000.csv`
   - `online_customers_2000.csv`
   - `online_orders_2000.csv`
   - `pos_products_1000.csv`
   - `pos_transactions_header_1000_v2.csv`
   - `pos_transactions_line_2000.csv`

   The application reads only from `data/raw/` by default. It writes derived tables to `data/processed/` and never overwrites source CSVs.

## Running the Application

From inside the `coffee-haven/` directory:

```bash
streamlit run app.py
```

## Running Tests

From inside the `coffee-haven/` directory:

```bash
pytest
```

## Generating Submission Deliverables

From the project root, run:

```bash
python scripts/generate_deliverables.py
```

The script rebuilds the integrated data, creates the Word assignment report, creates a 12-slide PowerPoint with speaker notes, runs the test suite, records test output in `docs/testing_evidence.md`, and packages the source, local datasets, report, presentation and evidence as `Coffee_Haven_Submission.zip`. It requires the dependencies in `requirements.txt`.
