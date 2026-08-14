# Official data sources

## Canonical registry

Brand Price Monitor starts discovery at the Serbian Open Data Portal reuse page:

`https://data.gov.rs/sr/reuses/cenovnici-po-uredbi/`

The Microsoft Power BI page linked from that record is only a reference visualization. The application does not scrape, automate, or depend on Power BI.

## Discovery algorithm

The provider downloads the registry HTML with `httpx`, parses it with Beautiful Soup, locates the `used-datasets` / “Коришћени скупови података” section, takes only dataset links inside that section, canonicalizes them, and removes duplicates. It then visits every dataset page. Dataset JSON-LD is preferred because it contains the publishing organization and current resource metadata; equivalent visible HTML is the fallback.

During development verification on 14 August 2026, the canonical page advertised and yielded **27 dataset pages**. This number is not stored as an application constraint.

## Resource selection

CSV resources with `text/csv` metadata and names equivalent to `cene-proizvoda` receive the highest score. Auxiliary EAN lists, codebooks (`sifarnik`), store lists (`spisak-mpo`), documentation, and non-CSV formats are excluded. All genuine price resources that remain are processed. Each downloaded candidate must still pass header validation for product, brand, retailer format, price-list date, and regular price. EAN and promotion columns improve the candidate but are not mandatory.

No dated resource URL is application configuration. Dataset pages are the stable discovery points; the current dated URLs are read afresh from their metadata.

## Expected schema and normalization

The portal documents Serbian fields for category, product name, brand, EAN, unit, retailer/format, price-list date, regular/unit/discount price, discount validity, and VAT. Unicode dashes, asterisks, capitalization, accents, and common synonymous headers are normalized into the internal schema described in the README. Unknown raw source values are retained on observations for auditing.

## Caching

Resources are streamed to a per-resource cache. Metadata stores the current resource/permalink, hash, ETag, Last-Modified, byte length, and download time. A matching publisher hash or HTTP 304 reuses the file. A changed resource creates/updates the cache input without overwriting database history; observations are independently deduplicated with a stable fingerprint.

## Development verification sources

The parser was verified against the live canonical registry and, among others, the current dataset pages for:

- Lidl: `https://data.gov.rs/sr/datasets/cenovnici-proizvoda-po-uredbi-o-obaveznoj-evidenciji-i-dostavljanju-cena-13/`
- Domaća trgovina / Aroma: `https://data.gov.rs/sr/datasets/cenovnici-proizvoda-po-uredbi-o-obaveznoj-evidenciji-i-dostavljanju-cena-10/`
- Gomex: `https://data.gov.rs/sr/datasets/cenovnici-proizvoda-po-uredbi-o-obaveznoj-evidenciji-i-dostavljanju-cena-23/`
- Europrom: `https://data.gov.rs/sr/datasets/cenovnici-proizvoda-po-uredbi-o-obaveznoj-evidenciji-i-dostavljanju-cena-24/`
- BB Trade / Persu: `https://data.gov.rs/sr/datasets/cenovnici-proizvoda-po-uredbi-o-obaveznoj-evidenciji-i-dostavljanju-cena/`

## Live Benlian validation (14 August 2026)

The bounded live integration test downloaded the canonical reuse page successfully and discovered **27** dataset links. It parsed current resources for multiple organizations, recognized the official schema in Lidl, Domaća trgovina, and DIS price CSVs, and skipped resources above the configured 150 MB smoke-test ceiling.

The first genuine match in that bounded traversal was:

- Organization: **PROIZVODNO I TRGOVINSKO PREDUZEĆE DIS DOO KRNJEVO**
- Stable dataset page: `https://data.gov.rs/sr/datasets/cenovnici-proizvoda-po-uredbi-o-obaveznoj-evidenciji-i-dostavljanju-cena-8/`
- Current resource filename at validation time: `cene-proizvoda-ptpdisdoo.csv`
- Matching rows: **609**
- Dynamically observed raw brand alias: **Benlian Food**

The alias above is a recorded validation result, not application matching logic. The same normalization and token rule is used for every selected brand.

One live candidate from Beltorg was marked incompatible during this smoke run because it did not expose a recognizable `retailer_format` header. The pipeline continued normally.
