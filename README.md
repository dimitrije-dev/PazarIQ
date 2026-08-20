<p align="center">
  <img src="assets/pazariq_github_banner.png" alt="PazarIQ — retail price intelligence" width="100%">
</p>

<h1 align="center">PazarIQ</h1>

<p align="center">
  <strong>Retail price intelligence from official Serbian open data.</strong><br>
  Track brands, compare retailers, detect price changes, and generate decision-ready reports.
</p>

<p align="center">
  <img alt="Python 3.12+" src="https://img.shields.io/badge/Python-3.12%2B-0A1D39?logo=python&logoColor=white">
  <img alt="PySide6" src="https://img.shields.io/badge/Desktop-PySide6-1BAA6D?logo=qt&logoColor=white">
  <img alt="Tests" src="https://img.shields.io/badge/tests-41%20passing-1BAA6D">
  <img alt="Platforms" src="https://img.shields.io/badge/platform-macOS%20%7C%20Windows%20%7C%20Linux-0A1D39">
  <img alt="License" src="https://img.shields.io/badge/code%20license-MIT-718079">
</p>

---

PazarIQ is a cross-platform desktop application that discovers official retail
price lists, builds a reliable local price history, and turns raw pricing data
into clear answers: **where a product is cheapest, how much can be saved, and
what changed recently**.


## Why PazarIQ

Official price resources are spread across retailer dataset pages, change over
time, and often differ in encoding, delimiter, column naming, and file size.
PazarIQ handles that complexity automatically and keeps the interface focused on
useful business information.

| Capability | What it provides |
|---|---|
| Official source discovery | Finds current retailer datasets from the Serbian Open Data Portal |
| Reliable normalization | Handles Serbian headers, encodings, decimals, EANs, and promotion dates |
| Valid-price protection | Treats `0 RSD` as unavailable and uses the next valid price |
| Retailer comparison | Shows the cheapest retailer, potential saving, price index, and cheapest share |
| Price history | Stores idempotent observations locally in SQLite |
| Unit-price comparison | Compares per kilogram or litre when pack sizes differ |
| Trend over time | Tracks how each retailer's price index moved across price-list dates |
| Price alerts | Checks user-defined thresholds after every run and reports each fact once |
| Decision-ready reports | Creates concise Excel, HTML, and meaningful chart outputs |
| Unattended operation | Runs the whole workflow headless from cron, launchd, or Task Scheduler |
| Fast desktop workflow | Runs discovery and analysis in the background with cache reuse and cancellation |

## Product experience

- **Price overview** — immediate KPIs, best valid prices, savings, and recent changes.
- **Quick analysis** — a practical bounded scan of selected official resources.
- **Products** — searchable current-price statistics, unit prices, and 30-day trends, matched primarily by EAN.
- **Retailers** — price index and cheapest share, calculated on common products only.
- **History** — every stored official observation, filterable.
- **Alerts** — thresholds that are checked after every analysis, manual or scheduled.
- **Reports** — generated Excel and HTML outputs in one place.
- **Settings** — brands, learned aliases, optional SMTP delivery, storage, and automation.

Every table can be copied or exported to CSV from its right-click menu.

Missing, zero, and negative retail prices are excluded from comparisons,
averages, charts, and reports. If the cheapest record is `0 RSD`, PazarIQ uses
the next lowest positive price. A valid promotional price can still be used when
the regular price is unavailable.

## Quick start

Python 3.12 or newer is required.

### macOS

```bash
./run_macos.command
```

### Windows

```text
run_windows.bat
```

### Linux

```bash
./run_linux.sh
```

The launchers create a virtual environment, install missing dependencies, and
start the application. For a deterministic offline preview:

```bash
./run_macos.command --demo
```

Demo data is stored separately and never enters the live database.

## Developer setup

```bash
git clone https://github.com/dimitrije-dev/PazarIQ.git
cd PazarIQ
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
python run.py --demo
```

Run the test suite:

```bash
pytest
```

Build a native application for the current operating system:

```bash
python scripts/build.py
```

PyInstaller bundles are platform-specific, so macOS, Windows, and Linux builds
must be produced on their respective operating systems.

## Unattended runs

The complete workflow — discovery, download, normalization, history, reports,
alerts, and optional email — also runs without a window:

```bash
python run.py --headless
```

| Flag | Effect |
|---|---|
| `--brand "Name"` | Analyse a specific brand instead of the selected one |
| `--all-retailers` | Refresh every discovered retailer instead of a bounded set |
| `--limit N` | Maximum retailers for a bounded run (default: 4) |
| `--email` | Send the report using the SMTP settings from the application |
| `--no-reports` | Update the price history only |
| `--refresh` | Ignore the cache and re-download every selected file |

The exit code is `0` on success, `1` when the run finished with warnings or was
cancelled, and `2` when the requested brand does not exist, so a scheduler can
act on the result. Progress is written to the standard application log.

Daily run at 07:00 with cron or launchd:

```text
0 7 * * *  /path/to/PazarIQ/.venv/bin/python /path/to/PazarIQ/run.py --headless --email
```

On Windows, point Task Scheduler at `pythonw.exe` with the same arguments.
Settings → Storage & automation shows the exact command for this installation.

## Alerts

An alert is a rule plus a number: price below or above a threshold, or a drop or
rise of at least a given percentage. Rules can be limited to one product, one
retailer, or both. Every analysis — desktop or scheduled — evaluates them, and a
triggered fact is recorded once, so repeating a run stays quiet.


## How it works

```mermaid
flowchart LR
    A["Serbian Open Data Portal"] --> B["Dataset discovery"]
    B --> C["Resource validation and cache"]
    C --> D["Polars filtering and normalization"]
    D --> E["SQLite price history"]
    E --> F["Comparison analytics"]
    F --> G["Desktop UI and reports"]
```

1. The canonical reuse page provides stable retailer dataset links.
2. Current resource metadata is read from JSON-LD with an HTML fallback.
3. Candidate files are scored, validated, streamed, and conditionally cached.
4. Polars filters the selected brand early to reduce memory and processing time.
5. EAN-first matching and stable fingerprints protect product identity and history.
6. The analytics layer calculates current prices, changes, savings, and retailer metrics.

See [docs/data-sources.md](docs/data-sources.md) for source provenance and
discovery details.

## Data rules

- EAN values remain strings so leading zeroes are preserved.
- Promotion prices are used only inside their known validity dates; a missing
  start or end is treated as an open bound.
- `0 RSD`, negative values, and missing prices are treated as unavailable.
- Current price means the newest **valid** observation per product and retailer.
- Without an EAN, products are merged only when normalized name and unit match.
- History inserts are idempotent and identified by stable observation hashes.
- Unit prices come from the official `Cena po jedinici mere` column, never from
  a pack size parsed out of a product name.
- The price index is rebuilt per date from products sold by at least two
  retailers, so a trend line follows prices and not the product mix.
- A failure in one retailer source becomes a warning and does not stop others.

## Reports and storage

Reports are created under:

```text
reports/YYYY-MM-DD/<brand-slug>/
```

The workbook includes Overview, Best Prices, All Current Prices, Price Changes,
Retailer Comparison, and Source Notes. Full history stays in SQLite rather than
overloading the report. Charts — retailer comparison, best savings, price
changes, and the price index over time — are generated only when the underlying
data makes the comparison meaningful.

Downloaded price files are a disposable cache. Settings → Storage & automation
reports how much space they use and can delete them without touching the price
history.

Normal application data, cache, and logs use OS-standard directories through
`platformdirs`. Local databases, downloaded datasets, logs, reports, environment
files, and builds are excluded from version control.

## Security and privacy

PazarIQ does not require API keys. Optional SMTP passwords are stored through the
operating system keyring and are never written to the repository or SQLite.
Email delivery is optional; all analytics and reports work locally without it.

Please report suspected vulnerabilities privately according to
[SECURITY.md](SECURITY.md). Do not post secrets or unpatched vulnerability details
in public issues.

## Project structure

```text
app/
├── headless.py    Unattended run for schedulers
├── sources/       Official dataset discovery
├── ingestion/     Downloading, validation, parsing, normalization
├── database/      SQLAlchemy models, additive migrations, and sessions
├── services/      Analysis, alerts, and application workflows
├── analytics/     Current prices, changes, metrics, and charts
├── reporting/     Excel and HTML report generation
├── email/         Optional keyring-backed SMTP delivery
└── ui/            PySide6 desktop interface
```

## License and brand

The application source code is available under the [MIT License](LICENSE).
Official datasets retain their publisher and open-data licensing.

The PazarIQ name, logo, icon, and visual identity are not licensed under MIT.
Forks and derivative products must follow [TRADEMARKS.md](TRADEMARKS.md) and
replace the PazarIQ branding unless written permission has been granted.

---

<p align="center">
  <img src="assets/pazariq_logo.png" alt="PazarIQ" width="360">
</p>

<p align="center">
  <sub>Track prices. Understand the market. Act with confidence.</sub>
</p>
