# 2D-IV Literature Pipeline

A semi-automatic, provenance-preserving workflow to build a curated database of experimental current-voltage curves and contact-resistance metadata for two-dimensional devices.

## What it does

1. Searches OpenAlex and Crossref using configurable 2D-device queries.
2. Deduplicates by DOI/title and ranks likely experimental I-V/contact-resistance papers.
3. Uses Unpaywall to locate lawful open-access copies.
4. Scans public landing pages for supplementary/source-data links.
5. Downloads openly accessible files without bypassing authentication, paywalls, CAPTCHAs, or access controls.
6. Unpacks ZIP files and detects I-V columns in CSV, TSV, TXT, DAT, JSON, XLS, and XLSX tables.
7. Exports paper metadata, file provenance, normalized I-V points, inventory, and a manual-review queue to CSV and Excel.

## Important limitation

No robust general method can automatically recover numerical curves from every published plot. Image-only curves and complex PDF tables are placed in `review_queue.csv`. Digitize those with WebPlotDigitizer or request raw data from authors, then add the values with full provenance.

## Installation (macOS/Linux)

```bash
cd 2d_iv_literature_pipeline
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp config/settings.example.yml config/settings.yml
```

Edit `config/settings.yml`. An OpenAlex API key is optional in the template but may be required for sustained/high-volume access under current OpenAlex policies.

## Run

```bash
python run_pipeline.py --stage search --limit 250
python run_pipeline.py --stage download --limit 250
python run_pipeline.py --stage extract --limit 250
```

Or:

```bash
python run_pipeline.py --stage all --limit 250
```

## Output files

- `outputs/processed/papers.csv`: one row per selected paper.
- `outputs/processed/files.csv`: download status, source URL, checksum, local path.
- `outputs/processed/data_inventory.csv`: detected tables and candidate columns.
- `outputs/processed/iv_curves.csv`: normalized long-form voltage/current points.
- `outputs/processed/review_queue.csv`: files requiring manual inspection/digitization.
- `outputs/processed/2D_IV_database.xlsx`: convenience workbook with the same tables.

## Recommended curation rules

- Preserve raw files unchanged and store SHA-256 checksums.
- Never infer Rc labels from an I-V curve unless the extraction method is explicitly documented.
- Separate `reported Rc` from `recalculated Rc` and record units and width normalization.
- Record whether Rc is total, per-contact, width-normalized (Ω·µm), or specific contact resistivity (Ω·cm²).
- Do not mix transfer curves (Id–Vg) and output curves (Id–Vd) without curve-type labels.
- Record temperature, gate bias, drain bias range, sweep direction, device geometry, dielectric, contact metal, layer count, and extraction method.

## Compliance

This code accesses only URLs that are openly returned by scholarly APIs or public landing pages. It does not circumvent access controls. Publisher terms, repository licenses, robots policies, and data reuse licenses remain controlling.
