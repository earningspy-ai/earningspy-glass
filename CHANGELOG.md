# Changelog

All notable changes to earningspy-glass, which uses
[semantic versioning](https://semver.org/). Before 1.0, a breaking change raises the minor
version. This file is written by the release process.

## [0.2.0](https://github.com/earningspy-ai/earningspy-glass/compare/v0.1.0...v0.2.0) (2026-11-29)


### Added

* **charts:** themes of your own, one object for every chart kind ([#6](https://github.com/earningspy-ai/earningspy-glass/issues/6)) ([e4457d4](https://github.com/earningspy-ai/earningspy-glass/commit/e4457d4f9dfbc578b85b70785ea4c8800dfe8574))
* **ui:** chart components for marimo dashboards, as the [marimo] extra ([#7](https://github.com/earningspy-ai/earningspy-glass/issues/7)) ([1a22d80](https://github.com/earningspy-ai/earningspy-glass/commit/1a22d80254c90002c97d5ff0b32e33185af81c13))


### Fixed

* **timeline:** keep the market-regime axis titled VIX, on its own scale ([#5](https://github.com/earningspy-ai/earningspy-glass/issues/5)) ([7e2dd36](https://github.com/earningspy-ai/earningspy-glass/commit/7e2dd360df4869071aa5ebae430c605cc6e95a66))


### Dependencies

* update plotly requirement from &lt;7,&gt;=5.22 to &gt;=5.22,&lt;8 ([#3](https://github.com/earningspy-ai/earningspy-glass/issues/3)) ([99a2a43](https://github.com/earningspy-ai/earningspy-glass/commit/99a2a43dd6d341e9a235f9d7a2d69eaaf82257a5))

## [0.1.0]

First release.

### Added
- **Peers** (`es.peers`): a company against its industry or sector, before and after
  its report, in ten charts.
- **Calendar** (`es.calendar`): a window of reports in seven charts, with filters.
- **Timeline** (`es.timeline`): a company across its own quarters, as bars, before
  against after, and as a radar.
- **Rows** (`es.rows`, `es.schema`): every view and column the API serves, as it
  serves them, every page of them.
- **Catalogue** (`es.catalog`): the fields on offer, no key needed.
- **Sample** (`sample`): invented companies inside the package, to try the charts without a key.
- **Errors** that say what happened and what to do, with the service's request id.
  A throttled or briefly unavailable service is retried.
- **Recipes**: every figure carries how it was made, without data or key.
