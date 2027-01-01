# Changelog

All notable changes to this project should be documented in this file.

## [0.3.0] - 2027-01-01

- Use the `techem_at:` namespace for calendar statistics while preserving existing sensors.
- Show the last closed month on each supported meter and offer a bounded archive import action.
- Update setup instructions for Home Assistant Marketplace.

## [0.2.0] - 2027-01-01

- Import calendar-month consumption as separate Home Assistant external statistics.
- Recover December heat consumption using verified December 31 annual closing
  readings instead of subtracting across the January reset.
- Backfill recent dates in bounded daily batches without changing live readings,
  existing entities, or existing history. Incomplete months remain gaps.

## [0.1.1] - 2026-08-15

### Fixed

- Updated login handling for Techem's current Liferay Jakarta action URLs
- Added support for the current object-style Liferay CSRF token

## [0.1.0] - 2026-03-13

### Added

- Initial public beta release
- UI config flow for `username`, `password`, and `unit_id`
- Native Home Assistant polling with `DataUpdateCoordinator`
- Sensor entities for active Techem meters
- Reauth, reconfigure, diagnostics, and manual refresh support
- HACS metadata and integration branding assets
- Public automated tests and separate local beta validation workflow
