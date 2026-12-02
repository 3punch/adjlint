# Changelog

All notable changes follow [Keep a Changelog](https://keepachangelog.com/) and the
project's interpretation of semantic versioning: breaking changes to rule codes,
finding shapes, or the factor formula bump the major version, because a rule that
starts or stops firing silently is a breaking change for a CI gate.

## Unreleased

### Added

- `adjlint audit --dates jalaali` reads every date column as Persian, so
  `1403/01/01` becomes 2024-03-20. It covers prices, corporate actions, adjusted
  closes and `--calendar` together, is never auto-detected (the same string is a
  legal date in both calendars), and names itself in the summary line as
  `dates=jalaali`. Timestamps are refused rather than silently truncated. The
  conversion is Borkowski's table in `adjlint.jalaali`, standard library only,
  validated against ICU day by day over 1800-01-01..2300-12-31. Refs #5.
- `--format github` prints one GitHub Actions workflow command per finding
  (`::error`, `::warning`, `::notice`) so a run annotates the file named by
  `--source-file`. `%`, CR and LF are percent-encoded in the message, and
  property values also encode `:` and `,`. The reporter leaves `line` unset;
  the file/line mapping belongs to the caller.
- `adjlint explain <code>` prints one rule's severity, the assumption and formula
  it tests, a worked example, and how to suppress it with `--disable`. An unknown
  code exits 2. Every `RULES` entry carries that contract in `detail`.
- CSV inputs are dialect-sniffed (comma, semicolon or tab) and the guess is
  checked against the columns each reader needs, so a separator that happens to
  appear inside a column name no longer wins. A `--delimiter` override covers
  pathological exports; when no candidate settles, the `ambiguous delimiter`
  error now shows the header it parsed instead of a generic missing-column
  complaint.
- `adjlint audit --profile-file market.json` loads one market profile from JSON
  (one entry of what `adjlint profiles` prints, not the whole catalog) and
  validates it; a bad field, rung or file is a named usage error instead of a
  traceback. `validate()` now also rejects `weekend_days` outside 0-6 and an
  unknown `timezone` (when the machine has a zone database to check against),
  and names the failing `band_ladder` rung.
- An audit that falls back to the flat `default_band` now says so in the
  report summary: `band-limit=default_band 20.00%` when no session band came
  from a ladder, and `band-limit=ladder+default_band 20.00%` when only some
  previous closes sat above every finite rung. Naming a partly ladder-checked
  audit after its fallback would discredit findings that are sound. An
  `AL001` fired from that fallback carries `band_source=default_band` plus
  a `fix=` hint. A report stays unchanged when every previous close is
  covered by a ladder rung, including a catch-all `None` last rung such as
  the bundled `tse` profile. Fixes #9.

## 0.1.0

First release: the rule engine, the CLI, and ten rules.

### Added

- `adjlint audit` -- lint one or many instruments from CSV, with `text`, `md` and
  `json` reports and CI-friendly exit codes (`0` clean, `1` findings, `2` usage).
- Corporate-action reference-price reconstruction for splits, bonus issues
  (capital increases), cash dividends, rights issues and mixed events, expressed
  as one formula over per-share terms.
- Backward adjustment-factor chains at fixed 10-decimal precision, so runs are
  byte-reproducible.
- Rules `AL001`-`AL010`: band-limit breach, action-not-applied, unclassified gap,
  duplicate event, robust outlier return, calendar misalignment, adjustment
  mismatch, OHLC inconsistency, frozen-price streak, base-price disagreement.
- `MarketProfile` price-band ladders with tick size and weekday calendar; bundled
  `generic` and `tse` profiles.
- `TradingCalendar` from an explicit session list or a profile weekday rule; the
  "session with no bar" check only runs against an explicit calendar.
- CSV readers that tolerate UTF-8 BOM, thousands separators, Persian and
  Arabic-Indic digits, `YYYY/MM/DD`, and UTC timestamps floored in the market
  timezone.
- Library API: `audit`, `audit_many`, `SymbolSeries`, `AuditConfig`,
  `resolve_actions`, `adjusted_series`, `adjustment_factor`, `render`.
- `adjlint rules` and `adjlint profiles` introspection commands.
- 65-test suite; CI on Python 3.10-3.13 with a job that asserts the README's
  worked example and the zero-dependency promise.

### Decisions

- No `--fix`, and no imputation. Missing reference prices are reported as
  `AL003` rather than guessed.
- No downloader, storage layer or scheduler. `adjlint` judges data it is given.
- Band-limit presets are configuration starting points; exchange policy numbers
  must be verified against the current directive.
