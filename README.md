# Techem Austria for Home Assistant

<img src="custom_components/techem/brand/logo.png" alt="Techem" width="220">

See readings and monthly consumption from the [Austrian Techem portal](https://kundenportal.techem.at) in Home Assistant.

[![Open in Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=NewFolk&repository=HA-Techem_at&category=integration)

## Get started

1. In **Settings → Marketplace**, add this repository from its link and install it. Restart Home Assistant when prompted.
2. Add **Techem Austria** under **Settings → Devices & services**. Enter your portal credentials and residential unit ID.

Requires Home Assistant **2026.3+** (Marketplace availability depends on your HA version). For manual installation, copy `custom_components/techem` into your HA configuration directory.

## Readings and history

- **Latest reading** shows the current meter total from Techem.
- **Last closed month** shows the latest confirmed monthly use and the two readings behind it.
- **Calendar history** uses Recorder series named `techem_at:monthly_…`. Add them to a **Statistics graph** with **Month** and **Change**. Existing cards using the old `techem:` series can switch to the same suffix under `techem_at:`.
### Import calendar history

The archive fills automatically: it checks up to four missing reading dates per
run, at startup and then about every 24 hours. **Update interval** controls
current meter readings only, not the archive.

For a manual import, open **Developer tools → Actions → YAML mode** and run:

```yaml
action: techem.import_history
data:
  from_month: "2026-04-01"
  to_month: "2026-06-01"
```

This checks April through June, inclusive. Use the first day of each month and
select up to three finished calendar months. For one month, use the same date
in both fields. The action only requests missing readings.

- `confirmed`: number of meters with verified consumption for that month.
- `missing_meters`: meters without enough verified readings to calculate it.
- `attempted_dates`: reading dates selected for fetching, not dates confirmed
  by the portal. An empty list means no requests were needed.

A missing month is a gap, not zero consumption. December heating uses the
December 31 annual closing reading, not the January reset.

[Technical notes](docs/TECHNICAL.md) · [Changelog](CHANGELOG.md) · [Releases](https://github.com/NewFolk/HA-Techem_at/releases)

Independent community integration; not affiliated with Techem.
