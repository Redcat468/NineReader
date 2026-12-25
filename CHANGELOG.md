# Changelog

All notable changes to NineReader. Format: [Keep a Changelog](https://keepachangelog.com/), versions: [SemVer](https://semver.org/).

## [1.0.0] - 2026-12-25

First public release. / Première version publique.

### Added
- **Profiles**: several readers on the same server, each with their own reading progress and "stop reading" list.
  Sign-in with a 4–8 digit PIN on the web and on the tablet; roles *administrator* (manages the library) and *reader*.
  Progressive lock-out after 5 wrong PINs.
- **First-launch wizard** (`/setup`, from the server PC only): language, library folder, administrator profile,
  hardware check with an enhancement-module recommendation, Claude Code add-on, tablet pairing with a QR code.
- **Windows installer** (per-user, no admin rights): embedded Python, start with Windows, private-network firewall rule,
  data kept in `%LOCALAPPDATA%\NineReader` across updates.
- **System-tray icon**: starts, watches and restarts the server; open, restart, stop, enhancement module, logs, start with Windows.
- **Claude Code add-on** in Settings → Import: detection, official installer, sign-in on the server PC, test.
  NineReader never stores Claude credentials; the API key is never used. Manual import is always available.
- **Web reader**: button (and `A` key) to switch between the enhanced and the original version of an enhanced book.
- **English** interface (web and Android), French remains available.
- Android: profile picker + PIN pad after pairing, profile switch in Settings, About section.

### Changed
- The FTP server (read-only access for third-party readers) is now **off by default**.
- Database schema v2 (automatic migration with a backup in `data/backups/`); existing reading progress goes to the first administrator.
- Android API v1 now requires a profile session (older apps are asked to update).

### Licence
- NineReader is free software under the **GNU GPL v3.0**. See `THIRD_PARTY.md` for bundled components.
