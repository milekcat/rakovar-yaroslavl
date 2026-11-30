# GAME-01..04 — audit 2026-11-28
Baseline main: app.py contains /api/game/profile, daily-ticket, spin, history, wheel_snapshot, prize admin CRUD and contests. Legacy points prize in sample data; inventory decrement and ticket concurrency require full transaction review on PostgreSQL. README describes prize admin but not playable puzzle. templates/games.html and static/games.js returned 404; this is not a complete tree inventory. Root AGENTS.md returned 404. Existing reward routes unchanged.
## Sources
https://github.com/phaserjs/examples — source MIT, assets explicitly excluded from commercial use.
https://github.com/rexrainbow/phaser3-rex-notes/blob/master/LICENSE — MIT; verify pinned version and compatibility before importing.
https://github.com/phaserjs/phaser — renderer candidate. https://phaser.io/packs/match3 is commercial Pro, not a free dependency. Reference pattern: deterministic logic separated from presentation, legal moves, cascades, reshuffle. No third-party source/assets copied in this iteration.
## Implementation
/static/game-hub.html is a standalone practice page served by Flask static handler if enabled. Three games: 8x8 match-4, twenty parameterized levels, six tiles, adjacent swaps, cascades, hint, deadlock recovery; memory six pairs; catch click targets for 30 seconds. No currency or prize issuance. Keyboard native buttons, responsive CSS. JS unit test: node tests/game-hub-engine.test.cjs. UI and full app tests pending.
## Remaining acceptance
GAME-01: authored/balanced level layouts, timer, specials, obstacles, progression, animations, mobile browser tests.
GAME-02: real arcade movement and difficulty, audio, original art.
GAME-03: cooking game still absent; memory is additional, not replacement.
GAME-04: server sessions, scoped customer identity, versioned level config, stored progress, replay validation, limits, atomic entitlement issuance, audit, ERP editor, analytics, kill switch; no trust in client score.
REW-01..03: remove new bonus rubles after migration agreement; eligible partner reward rules, legal review, atomic stock+ticket+entitlement, idempotency, concurrency tests, no paid random stakes. Keep legacy endpoints compatible.
UX: link hub into existing navigation after inspecting templates and CSP; browser screenshots, accessibility, performance, original commercially licensed art. Do not activate rewards until integration tests and legal approval.
Status IMPLEMENTED for isolated practice prototypes; NOT_VERIFIED for deployment and integration. Master spec remains authoritative. No production deploy.
