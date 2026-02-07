# Technology Risk Reporting Dashboard

Enterprise-grade executive risk dashboard and remediation tracking platform supporting governance committees and decision-making processes.

## Project Overview

This dashboard provides real-time visibility into technology risk posture across the organization, featuring:

- **Executive Risk Dashboard** — High-level risk heatmaps, KRIs, and trend analysis
- **Risk Heatmap Generator** — Interactive likelihood × impact heat matrices
- **Remediation Tracking** — Finding lifecycle management with SLA monitoring
- **GRC Metrics Engine** — KRI/KPI computation aligned to NIST CSF, ISO 27001, COBIT
- **Committee Reporting** — Automated report generation for governance committees

## Architecture

```
risk-reporting-dashboard/
├── main.py                       # Entry point & demo
├── requirements.txt
├── config/
│   └── dashboard_settings.json   # Thresholds, KRI targets, report config
├── src/
│   ├── __init__.py
│   ├── models/
│   │   ├── __init__.py
│   │   ├── risk_register.py      # Risk register entity model
│   │   ├── kri_metrics.py        # KRI/KPI data models
│   │   └── remediation.py        # Remediation item tracking model
│   ├── engine/
│   │   ├── __init__.py
│   │   ├── heatmap_generator.py  # Risk heatmap computation
│   │   ├── metrics_engine.py     # KRI/KPI calculations & trending
│   │   └── aggregator.py         # Cross-domain risk aggregation
│   ├── reports/
│   │   ├── __init__.py
│   │   ├── executive_dashboard.py  # Executive summary & KRI cards
│   │   ├── remediation_report.py   # Remediation status & SLA tracking
│   │   └── committee_report.py     # Board / governance committee reports
│   └── visualization/
│       ├── __init__.py
│       ├── heatmap_renderer.py   # ASCII + HTML heatmap output
│       └── trend_charts.py       # Trend line / sparkline generators
├── data/
│   ├── sample_risk_register.json
│   └── sample_kri_data.json
├── tests/
│   └── test_dashboard.py
├── .gitignore
└── README.md
```

## Key Features

### Risk Heatmap
- 5×5 Likelihood × Impact matrix
- Color-coded risk zones (Critical → Very Low)
- Per-domain and aggregate views

### KRI Dashboard
- Key Risk Indicators with targets, thresholds, and breach alerts
- Monthly trending with directional indicators
- Category groupings (Security, Compliance, Operational, Financial)

### Remediation Tracker
- Finding lifecycle: Open → In Progress → Remediated → Verified
- SLA adherence tracking with overdue escalation
- Owner accountability and aging analysis

### Committee Reports
- Quarterly board-ready Markdown and HTML reports
- Risk appetite alignment analysis
- Year-over-year comparisons

## Usage

```bash
# Run full demo
python main.py

# Reports are generated in reports_output/
```

## Tech Stack

- **Python 3.10+** — Core engine
- **Jinja2** — HTML report templating
- **Rich** — Terminal dashboard rendering
- **Plotly** (optional) — Interactive charts

## Frameworks Aligned To

| Framework     | Coverage |
|---------------|----------|
| NIST CSF 2.0  | Identify, Protect, Detect, Respond, Recover |
| ISO 27001     | Annex A controls mapped to KRIs |
| COBIT 2019    | Governance & management objectives |
| COSO ERM      | Risk appetite and tolerance alignment |
