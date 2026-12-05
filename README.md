![GigNado](assets/cover.png)

*Product concept — named marketplace integrations are planned, not currently supported.*

# GigNado

Stop searching. Start earning.

## v0.2.0
Local-first Chrome MV3 extension with manual page scanning, saved candidates, a dashboard, minimum payout and hourly filters for authorized JSON feeds, five-minute background polling and new-match badge/notification attempts.

## Install
Open chrome://extensions, enable Developer mode and load the extension directory. Open extension Details > Extension options for the dashboard.

## Authorized feed setup
Add an HTTPS endpoint you own or have explicit permission to poll. Grant its origin permission when prompted. The endpoint must return a JSON array of objects with id, title, amount (USD number), minutes (optional number), and url (HTTP or HTTPS). See test/feed.json for fictional examples. Host the sample on an authorized HTTPS server to test polling. No live marketplace feeds are included. Browser must be running; polling is best effort.

## Roadmap
- Verify platform permissions and build approved adapters
- Browser integration testing and notification compatibility
- Accounts, earnings tracking and subscription billing
- Chrome Web Store release

No automatic acceptance. Candidate payouts are not verified. No affiliation with named platforms.
