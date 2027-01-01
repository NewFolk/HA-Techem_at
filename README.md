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
- Recent history fills automatically. Use **Techem: Import calendar history** (`techem.import_history`) to fetch missing data for up to three closed months at a time. Missing readings leave gaps. December heating uses the December 31 annual closing reading, not the January reset.

[Technical notes](docs/TECHNICAL.md) · [Changelog](CHANGELOG.md) · [Releases](https://github.com/NewFolk/HA-Techem_at/releases)

Independent community integration; not affiliated with Techem.
