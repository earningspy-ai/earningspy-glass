# Changelog

All notable changes to earningspy-glass, which uses
[semantic versioning](https://semver.org/): a breaking change raises the major version
(before 1.0 it raised the minor). 1.0.0 and 1.0.1 were tagged but never published, so 1.0.2
is the first 1.x on PyPI. This file is written by the release process.

## [1.1.0](https://github.com/earningspy-ai/earningspy-glass/compare/v1.0.2...v1.1.0) (2027-01-01)


### Added

* **timeline:** set any measure beside the bars, on its own axis, as a line or as bars ([84be5f2](https://github.com/earningspy-ai/earningspy-glass/commit/84be5f2a7aeb3afb020482ce9f9a3f186cc44aec))
* **ui:** a Reset on every card, the other cards keep the reader's choices ([84be5f2](https://github.com/earningspy-ai/earningspy-glass/commit/84be5f2a7aeb3afb020482ce9f9a3f186cc44aec))
* **ui:** the measures of a timeline's bars follow the pick, offering only those on its scale ([84be5f2](https://github.com/earningspy-ai/earningspy-glass/commit/84be5f2a7aeb3afb020482ce9f9a3f186cc44aec))
* **ui:** the timeline bars card sets the market, any measure or nothing beside the bars ([84be5f2](https://github.com/earningspy-ai/earningspy-glass/commit/84be5f2a7aeb3afb020482ce9f9a3f186cc44aec))


### Fixed

* **charts:** money axes read in dollars, with billions as B ([84be5f2](https://github.com/earningspy-ai/earningspy-glass/commit/84be5f2a7aeb3afb020482ce9f9a3f186cc44aec))
* **peers:** grid a log axis at even distances, on labelled values ([#21](https://github.com/earningspy-ai/earningspy-glass/issues/21)) ([27a888d](https://github.com/earningspy-ai/earningspy-glass/commit/27a888d35a9dcae884cd11a63612d4c81d039501))
* **timeline:** keep a P/E multiple off a ratio's axis ([#23](https://github.com/earningspy-ai/earningspy-glass/issues/23)) ([4cf2764](https://github.com/earningspy-ai/earningspy-glass/commit/4cf2764f4655a14202a285d93565a55419484f73))

## [1.0.2](https://github.com/earningspy-ai/earningspy-glass/compare/v1.0.1...v1.0.2) (2026-12-25)


### Fixed

* **build:** publish 1.0, the first stable release, with everything listed under 1.0.0 (tagged, like 1.0.1, but never published) ([80d6db4](https://github.com/earningspy-ai/earningspy-glass/commit/80d6db46162100dca08536801a4372dd47bc4bd0))

## [1.0.1](https://github.com/earningspy-ai/earningspy-glass/compare/v1.0.0...v1.0.1) (2026-12-25)


### Fixed

* **build:** ship the signals sample, so the 1.0 package can be published ([#15](https://github.com/earningspy-ai/earningspy-glass/issues/15)) ([31600ad](https://github.com/earningspy-ai/earningspy-glass/commit/31600ad0c6aa26bb68285943f690277ae2b0e23e))

## [1.0.0](https://github.com/earningspy-ai/earningspy-glass/compare/v0.2.0...v1.0.0) (2026-12-25)


### Added

* **calendar:** each move across the report sits beside its measure, with an arrow, on a solid baseline ([b39ad23](https://github.com/earningspy-ai/earningspy-glass/commit/b39ad23844f5d9e399b0023e684d8e87f2e7ec24))
* **calendar:** shade the corner of a percentile scatter where both measures read best, name tickers beside their marks, and read the donut's total large ([b39ad23](https://github.com/earningspy-ai/earningspy-glass/commit/b39ad23844f5d9e399b0023e684d8e87f2e7ec24))
* **peers:** what each report changed reads with an arrow ([b39ad23](https://github.com/earningspy-ai/earningspy-glass/commit/b39ad23844f5d9e399b0023e684d8e87f2e7ec24))
* **scatter:** the peers and calendar scatters share one style: tickers beside their marks, named corners and the best one shaded ([b39ad23](https://github.com/earningspy-ai/earningspy-glass/commit/b39ad23844f5d9e399b0023e684d8e87f2e7ec24))
* **signals:** BUY and SELL read by shape too, no trade steps back, an unstated action is hollow, and each week is headed ([b39ad23](https://github.com/earningspy-ai/earningspy-glass/commit/b39ad23844f5d9e399b0023e684d8e87f2e7ec24))
* **signals:** fetch and chart the gold signals and the trade sheet ([785f758](https://github.com/earningspy-ai/earningspy-glass/commit/785f758178d6fff233f619486735e7554df291d1))
* **themes:** an earningspy theme in the brand's colours and font, with company logos and a sample chip ([b39ad23](https://github.com/earningspy-ai/earningspy-glass/commit/b39ad23844f5d9e399b0023e684d8e87f2e7ec24))
* **themes:** theme options for title weight, hover colours, a weak-reading colour, anchor focus and logos ([b39ad23](https://github.com/earningspy-ai/earningspy-glass/commit/b39ad23844f5d9e399b0023e684d8e87f2e7ec24))
* **ui:** cards framed in the chart's theme, with a sample or live badge ([b39ad23](https://github.com/earningspy-ai/earningspy-glass/commit/b39ad23844f5d9e399b0023e684d8e87f2e7ec24))


### Fixed

* **calendar:** the treemap loses its dark band ([b39ad23](https://github.com/earningspy-ai/earningspy-glass/commit/b39ad23844f5d9e399b0023e684d8e87f2e7ec24))
* **peers:** the scatter's axes read a return as a percent and a multiple with an x ([b39ad23](https://github.com/earningspy-ai/earningspy-glass/commit/b39ad23844f5d9e399b0023e684d8e87f2e7ec24))
* **timeline:** a radar's legend sits on its right, clear of the title ([b39ad23](https://github.com/earningspy-ai/earningspy-glass/commit/b39ad23844f5d9e399b0023e684d8e87f2e7ec24))


### Internal

* release 1.0.0 ([d367fa6](https://github.com/earningspy-ai/earningspy-glass/commit/d367fa670df05720e4cb470d2ce0eb78317eb297))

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
