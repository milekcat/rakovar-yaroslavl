# Cross-platform release requirements
Status DESIGNED; reconcile local PC and existing assets before implementation. Preserve Flask API, data and existing clients.

| ID | Priority | Acceptance |
|---|---|---|
| XP-01 | P0 | Responsive storefront, account, checkout, games and ERP at 320–1440 CSS px; no horizontal overflow except intentional tables; touch targets >=44 CSS px, safe areas, keyboard, accessible focus, reduced motion |
| XP-02 | P0 | Shared API and identity linking across web/MAX/Android/PWA; server verifies MAX signed launch data per current official SDK; replay prevention, explicit account linking, no trust in client IDs |
| XP-03 | P0 | MAX host adapter for viewport, theme, back, lifecycle, external payment and deep links; verify current SDK capabilities and bot registration; graceful fallback |
| XP-04 | P0 | PWA manifest, icons, HTTPS, versioned service worker, offline shell; never cache private API, payment, admin or authenticated HTML; update prompt and logout cache cleanup |
| XP-05 | P0 | Android customer app and separate courier app; shared API, secure session storage, verified links, no embedded secrets; courier native foreground GPS; signed build and physical device tests |
| XP-06 | P0 | Checkout, weight revision acceptance, payment reconciliation and chat work across platforms; provider redirects never authorize settlement; preserve pending order after app resume |
| XP-07 | P1 | Shared design tokens, responsive branded backgrounds, optimized media, native scroll, bottom navigation, sticky cart, accessible game controls; CMS previews per viewport |
| XP-08 | P0 | Test Chrome Android, Safari iOS, installed PWA, actual MAX Android/iOS hosts and APK on physical devices; slow/offline network, keyboard, rotation, safe areas, auth expiry, payment return, update, accessibility |
| XP-09 | P1 | Platform capability matrix for push, sharing, install, permissions and external navigation; no assumption of browser APIs in MAX; analytics deduplicated without PII |

Dependencies: local reconciliation, existing auth/API audit, payment and delivery release gates. MAX SDK versions, Android toolchain and payment host behavior NOT_VERIFIED. No production deploy or existing code changes. PWA offline mode does not accept real orders or payments without server confirmation. Customer and courier APK must have separate permissions and app identities. ERP desktop-first with mobile task views, no forced desktop table layout. Target LCP <=2.5s, INP <=200ms, CLS <=0.1 at p75, measure rather than claim. Release only after cross-platform regression and owner approval.
