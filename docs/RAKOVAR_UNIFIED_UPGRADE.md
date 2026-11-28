# RAKOVAR Business OS — unified upgrade baseline
2026-11-28. Integration branch feat/website-integration, draft PR #13. This document consolidates requirements, not proof of implementation.
## Precedence and release sequence
Latest requirements override historical proposals: no new bonus rubles; preserve existing balances pending approved migration; partner prizes, discounts and promo codes instead. Website and ERP release first, courier and customer Android builds follow shared API readiness. Local PC may be ahead of GitHub: reconcile HEAD, dirty files, media, DB, configs and backups before merge. Render is optional preview, not assumed production. No production deployment, real payments or destructive migrations without approval.
P0: baseline audit and regression; actual catalog; weight revision and acceptance; immutable invoice and verified settlement; authentication and permissions; responsive web/MAX/PWA; assignment and handover gates; backup and recovery.
P1: premium design studio, customer journey, partner rewards, server-validated games, ERP modules, mail center, courier GPS/chat/payroll reports, native Android clients.
P2: optimization, advanced analytics, AI and external integrations after core acceptance.
## Shared contracts
One server-side identity and order source of truth; separate customer/courier/staff scopes. No client-authorized payment or reward. Payroll reports arbitrary inclusive dates, historical tariff versions, XLSX/PDF/CSV and accountant-approved 1C mapping. Native courier foreground GPS only during active delivery. No fake location or payment. Cross-platform parity subject to verified host capabilities.
## Evidence and status
Source snapshots below are retained verbatim for traceability; historical status claims are not fresh test results. New code on integration branch is not deployed or fully integration-tested. APK not built. Resolve conflicting requirements using precedence above. Validate all routes, migrations, CI and physical devices before release. Do not count documentation as implementation.

---
## Source snapshot: docs/RAKOVAR_MASTER_UPGRADE.md
Blob: 6280e0b6eee5233aace03ccf6d0a26ee2286d763

# РАКОВАРЪ — мастер-спецификация развития
Версия 1.0 · 2026-11-28 · рабочий документ, не отчёт о готовности.

## 1. Управление требованиями
Цель: коммерческая ресторанная платформа с собственной торговлей, ERP, персоналом, доставкой, играми и партнёрскими кампаниями. Не заменять работающий Flask/PostgreSQL/vanilla JS без ADR и доказанной необходимости. SQLite — локальная проверка. Этот документ дополняет прежние ТЗ; при конфликте новых и старых требований фиксировать решение, не удалять историю. Новое решение владельца: никаких новых бонусных рублей.
Статусы: DESIGNED, IMPLEMENTED, TESTED, NOT_VERIFIED, BLOCKED. Приоритет P0 — безопасность/торговля/данные; P1 — эксплуатация и UX; P2 — развитие. Для каждой задачи при обновлении записывать commit, файлы, тесты, доказательство, дату, блокер. Не считать README доказательством тестирования.
Источники текущего состояния: README.md, docs/STORE_OPERATIONS_2026-11-11.md (прочитаны 28.11); фактический код, CI, локальный HEAD и публичный сайт не проверены. README описывает 59 опубликованных из 74 карточек, 5 размеров раков, checkout при получении, RBAC, MFA, склад, бонусы, интеграции; всё это NOT_VERIFIED на текущем runtime. Онлайн-эквайринг и восстановление пароля документированы как отсутствующие. Цены и остатки требуют подтверждения. Render preview DB по документации истекает 10.12.2026; проверить отдельно. Основной сценарий эксплуатации по предыдущему решению — ПК + GitHub + Cloudflare Tunnel; Render не считать production по умолчанию.

## 2. Реестр работ
Все строки ниже DESIGNED, реализация NOT_VERIFIED до аудита. Зависимости указаны после приоритета.
| ID | Приоритет / зависимости | Требование и критерий приёмки |
|---|---|---|
| AUD-01 | P0 / — | Сверить HEAD, ветки, dirty state, AGENTS.md, дерево, зависимости, миграции, CI, локальную и публичную версии. Зафиксировать baseline и матрицу старых ТЗ. |
| OPS-01 | P0 / AUD-01 | Проверить локальный HTTP, tunnel, DNS/TLS, внешний HTTP, логи и соответствие версии; восстановить доступ без раскрытия порта и секретов. Не переключать хостинг без решения владельца. |
| OPS-02 | P0 / AUD-01 | Backup PostgreSQL, проверка восстановления на изолированной БД, RPO/RTO согласовать; проверить срок Render DB, не покупать тариф. |
| CAT-01 | P0 / AUD-01 | Сверить VK и официальный каталог, реальные фото, цены, состав, 5+ размеров живых раков; неполные карточки — черновики; никаких выдуманных позиций. |
| CAT-02 | P1 / CAT-01 | Конструктор сетов: бюджет, гости, вес, состав, аллергены, доступность, сохранение и повтор; сервер пересчитывает итог. |
| ORD-01 | P0 / CAT-01 | Двухэтапный заказ весового товара: оценка по кг, подтверждение оператором точного веса, новая версия расчёта, согласие клиента, счёт. Фиксированные блюда без перевзвешивания. |
| ORD-02 | P0 / ORD-01 | ЮKassa sandbox: идемпотентность, сверка суммы/валюты/статуса, webhook, возврат, фискализация и чек; без реальных платежей до разрешения. |
| ORD-03 | P0 / ORD-01 | История заказа, чат клиента и оператора, фото чека с ACL, уведомления, повтор заказа; изоляция чужих заказов. |
| DEL-01 | P1 / ORD-01 | Зоны, минимальная сумма, пороги бесплатной доставки, расписание, самовывоз, исключения, приоритет правил; серверные тесты границ. |
| DEL-02 | P1 / DEL-01 | Кабинет курьера: назначение, маршрут, статусы, подтверждение вручения, минимум персональных данных, отзыв доступа. |
| INV-01 | P0 / ORD-01 | Резерв/списание/возврат, партии, сроки, инвентаризация, единицы и журнал; конкурентные заказы не дают отрицательного остатка. |
| REW-01 | P0 / AUD-01 | Отключить новые cashback и оплату бонусными рублями; инвентаризация старых обязательств, согласованный переход, неизменяемая история, обратимая миграция. |
| REW-02 | P1 / REW-01 | Партнёры, кампании, подарки, купоны, скидки, сертификаты, лимиты, сроки, сегменты, рефералы; атомарная выдача и погашение. |
| REW-03 | P1 / REW-02 | Колесо и розыгрыши: серверный результат, версии правил, лимиты фонда, журнал, защита от повторов; юридическое согласование до запуска. |
| GAME-01 | P1 / REW-02 | Match-4: 20 уровней, цели, таймер/ходы, каскады, комбо, препятствия, пауза, подсказки, доступность, проверка отсутствия ходов. |
| GAME-02 | P2 / GAME-01 | Большой улов: аркада на реакцию, ежедневные задания, управляемая сложность. |
| GAME-03 | P2 / GAME-01 | Шеф РАКОВАРЪ: управление временем и заказами; дополнительно Морская память и коллекции после приёмки трёх игр. |
| GAME-04 | P1 / GAME-01 | Админка игр: версии уровней, расписания, награды, лимиты, аналитика, отключение, тестовый режим, античит. |
| UX-01 | P1 / AUD-01 | Фирменная дизайн-система: токены, типографика, контраст, компоненты, адаптивность, состояния ошибок/пустых данных/загрузки. |
| UX-02 | P1 / UX-01 | Полноэкранный фон всех нужных страниц, без зелёных провалов; управляемые изображения/видео, fallback, плавные переходы, reduced-motion. |
| UX-03 | P1 / UX-01 | Витрина, карточки, баннеры, плавающая корзина, мобильный checkout; клавиатура, фокус, отсутствие layout shift и scroll hijacking. |
| ADM-01 | P1 / UX-01 | ERP: навигация по ролям, поиск, фильтры, массовые действия с подтверждением, аудит, экспорт, dashboard, удобные мобильные состояния. |
| ADM-02 | P1 / ADM-01 | CMS: статьи, блоки, баннеры, фон, расписание публикаций, черновики, preview, медиатека, подсказки размеров, sanitization. |
| AUTH-01 | P0 / AUD-01 | Раздельные кабинеты, email/телефон + пароль, безопасное восстановление через подтверждённый канал, MAX при наличии официальной интеграции, RBAC/MFA сотрудников. |
| INT-01 | P1 / AUTH-01 | Центр интеграций VK/MAX/ЮKassa/web push: маскированные ключи, тест подключения, статусы, очереди, retry, аудит, отзыв ключа. |
| INT-02 | P2 / INT-01 | Mail Center ERP, маркетплейсы и Android/mini-app: отдельные адаптеры, официальные API, согласование домена и обработки данных. |
| SEC-01 | P0 / AUD-01 | CSRF/XSS/IDOR/SQLi, rate limit, загрузки, сессии, секреты, зависимости, PII, разграничение ролей; негативные тесты. |
| LEG-01 | P0 / REW-02 | Политика обработки данных, согласия, оферта, правила акций, фискализация, правовая оценка случайных призов и партнёрских условий. |
| QA-01 | P0 / AUD-01 | pytest SQLite/PostgreSQL, браузерные сценарии, API, мобильные viewport, доступность, нагрузка, регрессии; доказательства по commit. |

## 3. Проектирование механик
### Торговля
Разделить состояние заказа, платежа и доставки. Предлагаемый процесс: draft → submitted → weighing → awaiting_customer_confirmation → awaiting_payment (или COD confirmed) → preparing → ready → dispatched → completed; cancellation отдельными допустимыми переходами. Не менять существующие enum/API без карты потребителей. Хранить estimate и immutable revision фактических строк; Decimal для веса и деньги в копейках, правила округления и единицы централизованы. Изменение веса после согласия требует новой версии и согласия; оплаченный заказ корректируется через согласованный возврат/доплату, не переписыванием истории. Транзакция резерва, проверка версии, idempotency key, outbox. Проверять гонки и повтор webhook.
### Вознаграждения
Предлагаемые сущности Partner, Campaign, RewardDefinition, EligibilityRule, RewardInventory, Entitlement, Redemption, GameSession, DrawEvent, AuditEvent. Никаких новых денежных балансов; игровые очки только для прогресса, билеты не являются валютой. Приз: товар, скидка, промокод партнёра, сертификат с правилами. Статусы available/reserved/issued/redeemed/expired/revoked. Уникальные ограничения на выдачу и погашение, атомарный decrement, UTC + локальное отображение, версии правил, компенсация при отмене. Партнёр видит только свои кампании и агрегаты; не передавать PII без основания. Аналитика: стоимость привлечения, redemption rate, повторные покупки, маржа, партнёрская выручка. Нативная реклама — маркировка и согласование; не скрывать коммерческий характер.
### Игры
Match-4: детерминированный seed, сетка конфигурируется; начальное поле без готовых совпадений и с доступным ходом. Swap соседей → проверка линии 4+ → откат неверного хода или удаление → gravity → refill → каскады → проверка целей. Спецэлементы за 5+, пересечения и серии; баланс тестировать симуляциями. Уровни 1–5 обучение, 6–10 цели/ограничения, 11–15 препятствия, 16–20 комбинированные цели; конкретные параметры через версионированный JSON и playtest. Сервер выдаёт session/seed/version, валидирует последовательность ходов и результат, одноразовая выдача награды. Не доверять client score; ограничивать replay, частоту и невозможные действия. Аркада и кухня: фиксированный timestep, ограничение скорости событий, проверка правдоподобия и серверные лимиты; ценные призы не выдавать только по клиентской телеметрии. Колесо: сервер выбирает исход криптографически стойким RNG по утверждённым весам и доступности; клиент анимирует выбранный сектор. Не имитировать близкий выигрыш или скрыто менять вероятности. Без платных случайных ставок; правила и правовая проверка обязательны.
### UX и графика
Фирменная морская палитра согласуется с брендом, оригинальные ассеты раков/крабов/креветок. Фон как отдельный слой всей страницы, читаемость контента через overlay, адаптивный crop и responsive media. Нативный scroll по умолчанию; Lenis только после тестов touch/keyboard/reduced-motion. Анимации transform/opacity, ограничить частицы на слабых устройствах, lazy-load игр, остановка вне viewport. Целевые бюджеты (предложение): LCP <=2.5s, INP <=200ms, CLS <=0.1 на p75 после накопления реальных данных; лабораторные измерения отдельно. WCAG 2.2 AA как цель. Админка: таблицы с сохранёнными фильтрами, доступные формы, журнал, роли, preview и безопасное подтверждение опасных действий.

## 4. Каталог источников и решений
Все внешние кандидаты NOT_VERIFIED по конкретному commit, лицензии и совместимости. ADOPT/ADAPT/REFERENCE ниже — предварительный способ оценки, не разрешение на импорт. Перед использованием фиксировать URL, tag/SHA, LICENSE и лицензии ассетов, зависимости, CVE, тесты, размер, альтернативу, атрибуцию. Не исполнять install scripts и не отправлять приватный код внешним сервисам без проверки. GPL/AGPL/source-available и коммерческие ограничения требуют отдельного решения. Не копировать чужой брендинг.
### Торговля / ERP
- https://github.com/tastyigniter/TastyIgniter — REFERENCE: меню, филиалы, часы, заказы, роли; Laravel не переносить целиком.
- https://github.com/saleor/saleor — REFERENCE: checkout, inventory, promotions, fulfillment; Django/GraphQL не внедрять ради одного модуля.
- https://github.com/medusajs/medusa — REFERENCE: revisions, workflows, payment/refund, promotions.
- https://github.com/vendurehq/vendure — REFERENCE: state machines, акции; проверить copyleft.
- https://github.com/frappe/erpnext — REFERENCE: складские движения, закупки, отчётность.
- https://github.com/inventree/InvenTree — REFERENCE: партии и остатки.
- https://github.com/opensourcepos/opensourcepos — REFERENCE: касса.
- https://github.com/odoo/odoo — REFERENCE: связь ERP/CRM.
- https://github.com/VROOM-Project/vroom и https://github.com/Project-OSRM/osrm-backend — ADOPT-кандидаты маршрутизации; оценить инфраструктуру и данные карт.
- https://github.com/chatwoot/chatwoot — REFERENCE: операторский чат.
- https://github.com/directus/directus, https://github.com/payloadcms/payload, https://github.com/twentyhq/twenty — REFERENCE: CMS, права, CRM UX.
- https://github.com/offerkit/offerkit — кандидат REFERENCE: правила купонов и redemption; существование/лицензию/зрелость перепроверить.
### Игры
- https://github.com/phaserjs/phaser — ADOPT-кандидат: изолированный 2D runtime, lazy-loaded.
- https://github.com/rexrainbow/phaser3-rex-notes — ADAPT-кандидат: board/grid/input, проверить совместимость версии.
- https://github.com/CrazyTim/spin-wheel — ADOPT-кандидат: визуализация серверного исхода.
- https://github.com/pixijs/pixijs — альтернатива Phaser для графики, не ставить оба без причины.
- https://github.com/4ian/GDevelop — REFERENCE: игровые шаблоны.
- https://github.com/phaserjs/examples, https://github.com/Calinou/awesome-gamedev, https://gameprogrammingpatterns.com/ — механики и архитектура.
- https://kenney.nl/assets, https://opengameart.org/ — ассеты, проверять лицензию каждого файла.
- https://github.com/goldfire/howler.js, https://github.com/rive-app, https://github.com/airbnb/lottie-web — звук/анимации, загрузка по необходимости.
### UI
- https://github.com/tabler/tabler — ADAPT-кандидат для ERP без React.
- https://github.com/shadcn-ui/ui, https://github.com/DavidHDev/react-bits, https://github.com/magicuidesign/magicui, https://ui.aceternity.com/ — REFERENCE; переносить визуальный паттерн в vanilla JS/CSS, не тащить React.
- https://github.com/darkroomengineering/lenis, https://github.com/motiondivision/motion, https://github.com/greensock/GSAP — выбрать минимум после профилирования.
- https://github.com/davidjerleke/embla-carousel, https://github.com/nolimits4web/swiper — выбрать один carousel.
- https://github.com/lucide-icons/lucide, https://github.com/apache/echarts, https://github.com/gridstack/gridstack.js, https://github.com/SortableJS/Sortable — иконки, графики, dashboard, сортировка.
- https://github.com/codex-team/editor.js, https://github.com/GrapesJS/grapesjs — CMS; выбрать по модели контента и безопасности.
- https://github.com/floating-ui/floating-ui, https://github.com/mrdoob/three.js — позиционирование и опциональная 3D-графика.
- https://www.awwwards.com/, https://mobbin.com/, https://godly.website/, https://land-book.com/, https://www.gameuidatabase.com/, https://interfaceingame.com/ — визуальные референсы, не лицензия на копирование.
### Codex и контекст
- https://github.com/openai/codex, https://github.com/openai/skills, https://agentskills.io/, https://agents.md/, https://skills.sh/ — базовые источники.
- https://developers.openai.com/cookbook/examples/gpt-5/codex_prompting_guide — prompting, сверять с текущей версией.
- https://github.com/obra/superpowers, https://github.com/addyosmani/agent-skills, https://github.com/mattpocock/skills — инженерные процессы.
- https://github.com/nextlevelbuilder/ui-ux-pro-max-skill, https://github.com/MengTo/skills, https://github.com/Leonxlnx/taste-skill — дизайн.
- https://github.com/Graphify-Labs/graphify, https://github.com/oraios/serena, https://github.com/yamadashy/repomix, https://github.com/BurntSushi/ripgrep — адресный контекст.
- https://github.com/rtk-ai/rtk, https://github.com/JuliusBrussee/caveman, https://github.com/DietrichGebert/ponytail — кандидаты экономии; не скрывать ошибки и результаты тестов.
- https://github.com/Abdalkaderdev/awesome-coding-agent-skills, https://github.com/flaqai/awesome_codex_skills, https://github.com/jqueryscript/awesome-agent-skills, https://github.com/Rodert/awesome-skill — каталоги, проверять актуальность ссылок.
### QA/security
https://github.com/microsoft/playwright, https://github.com/storybookjs/storybook, https://github.com/GoogleChrome/lighthouse, https://github.com/dequelabs/axe-core, https://github.com/schemathesis/schemathesis, https://github.com/locustio/locust, https://github.com/PyCQA/bandit, https://github.com/gitleaks/gitleaks, https://github.com/aquasecurity/trivy, https://github.com/zaproxy/zaproxy. Проверки только на разрешённой изолированной среде; не сканировать production без согласия.

## 5. Рабочие промпты Codex
### Общий
Прочитай этот документ и применимые AGENTS.md. Выбери ID задачи и проверь фактический baseline. Найди минимальный набор файлов через rg/символы. Сопоставь существующие функции и потребителей, предложи минимальный совместимый diff. Выполни реализацию, миграцию при необходимости, целевые и регрессионные тесты, ревью diff. Обнови строку статуса с доказательствами. Не останавливайся на плане, но не утверждай, что тесты прошли без запуска. Не публикуй секреты, не делай production deploy, force-push, платные покупки или разрушительные операции.
### Исследование внешнего кода
Для выбранного ID сравни 2–3 кандидата с текущей реализацией. Изучи LICENSE, pinned SHA, точные файлы и API, транзитивные зависимости, безопасность, размер, поддержку и стоимость миграции. Решение ADOPT/ADAPT/REFERENCE/REJECT с обоснованием. При ADAPT сохраняй атрибуцию и лицензионные уведомления. Напиши собственный адаптер и тесты, не копируй весь репозиторий. Фиксируй источник и SHA в журнале ниже.
### Game director
Для GAME-01..04 спроектируй игровую петлю, состояния, управление мышью/касанием/клавиатурой, конфиги уровней, ассеты, аудио, производительность, баланс, античит и награды. Реализуй сначала один вертикальный срез, тестируй deterministic seed, каскады, deadlock, паузу, таймер, replay, лимиты и конкурентную выдачу. Затем масштабируй уровни. Отдельно проверяй мобильные устройства.
### Product designer
Для UX/ADM сделай инвентаризацию страниц и скриншоты до изменений. Определи токены и компоненты, состояния, сценарии клиента/оператора/курьера. Реализуй в текущем стеке, проверь viewport 360/390/768/1440, клавиатуру, reduced-motion, контраст, фокус, загрузку, отсутствие горизонтального overflow. Сравни до/после, измерь производительность. Не выдавай макет за работающий интерфейс.
### Commerce/security
Для ORD/REW/INV/Auth моделируй инварианты, транзакции, конкурентные запросы, idempotency, ACL и отказ внешних систем. Тесты на повтор, отмену, неверную сумму, чужой ID, истёкший купон, исчерпанный фонд, конфликт версии. Миграции только добавочные/совместимые с планом rollback; не удалять legacy без анализа.
### Экономия контекста
Короткий AGENTS.md и тематические .agents/skills/rakovar-{design,games,rewards,commerce,admin,security,testing,deployment}/SKILL.md после проверки поддержки версии Codex. Загружай только нужный skill и релевантные разделы. Не читать node_modules, бинарники, полные логи, дампы и .env. Сначала rg, затем диапазоны строк, diff и целевые тесты. Субагенты только для независимых задач, не дублировать контекст. Сохранять краткий checkpoint: ID, HEAD, решения, файлы, тесты, блокеры. Сравнивать расход токенов на одинаковых задачах, не обещать процент без измерений.

## 6. Этапы и контроль
1. AUD-01 + OPS-01/02: восстановление доступности и baseline.
2. P0 торговля, безопасность, миграция бонусов, данные и юридические условия.
3. P1 дизайн, ERP, партнёрские кампании, первая игра и колесо.
4. Остальные игры, курьеры, интеграции и аналитика.
5. Полная приёмка, backup/restore, нагрузка, утверждение владельцем, отдельное разрешение на production.
Definition of Done: функционал, права, ошибки, мобильность, тесты, миграции, документация, наблюдаемость, отсутствие утечек, доказательство commit. Не считать сохранение токена в админке доказательством готовой интеграции.
## 7. Журнал решений и доказательств
| Дата | ID | Решение / источник | Доказательство / статус |
|---|---|---|---|
| 2026-11-28 | REW-01 | Новые бонусные рубли исключены по решению владельца | DESIGNED; миграция NOT_VERIFIED |
| 2026-11-28 | AUD-01 | README и STORE_OPERATIONS прочитаны; стек Flask/PostgreSQL/vanilla JS | Документация, не runtime |
| 2026-11-28 | ALL | Каталог внешних кандидатов и требования зафиксированы | DESIGNED; внешние SHA и лицензии не проверены |

## 8. Business OS — расширение ERP
Все задачи DESIGNED / NOT_VERIFIED, кроме отдельно отмеченных. Ориентиры: https://iiko.ru/, https://rkeeper.ru/, https://saby.ru/presto/restaurant, https://www.odoo.com/industries/restaurant, https://pos.toasttab.com/, https://www.shopify.com/pos/omnichannel.
| ID | Приоритет / зависимости | Требования и приёмка |
|---|---|---|
| CORE-01 | P0 / AUD-01 | Единые справочники точек, складов, SKU, единиц, контрагентов; scoped RBAC, аудит, стабильные ID. |
| OMS-01 | P0 / ORD-01 | Заказы сайта, телефона, кассы, VK/MAX, агрегаторов; дедупликация, SLA, чат, история и версии. |
| WMS-01 | P0 / CORE-01 | Партии, FEFO, сроки, закупочная цена, резерв, перемещения, падёж, разморозка, пересорт, инвентаризация; баланс движений сходится. |
| SRM-01 | P0 / WMS-01 | Поставщики, договоры, заявки, сравнение цен/качества, приёмка, претензии, возвраты и задолженность. |
| MFG-01 | P0 / WMS-01 | Версионированные техкарты, брутто/нетто, выход, потери, полуфабрикаты, аллергены, фактическая себестоимость; исключить двойное списание. |
| KDS-01 | P1 / MFG-01 | Сенсорная кухня, станции, таймеры, приоритеты, комментарии, выдача; связь с заказом. |
| FIN-01 | P0 / OMS-01,WMS-01 | Управленческий ledger, P&L, ДДС, бюджеты, план-факт, задолженность, центры затрат; drill-down и сверка. |
| FIN-02 | P0 / FIN-01 | Кассовые смены, выписки, комиссии, возвраты, сверка эквайринга, экспорт 1С/Saby. |
| POS-01 | P1 / FIN-02 | Касса, весы, сканер, ККТ/ОФД через поддерживаемые драйверы, смешанная оплата, очередь, offline reconciliation. |
| HR-01 | P1 / CORE-01 | Сотрудники, роли, графики, табель, задачи, KPI, обучение, чек-листы, согласования. |
| CRM-01 | P1 / OMS-01 | Customer 360, согласия, RFM, обращения, отзывы, персональные предложения, отписка. |
| PART-01 | P1 / REW-02 | Партнёрские кабинеты, договоры, фонды, коды, CPA/CPL, атрибуция, маркировка рекламы, отчёты и изоляция. |
| BI-01 | P1 / FIN-01 | Кабинет владельца: выручка, маржа, food cost, списания, SLA, персонал, доставка, маркетинг, игры; детализация до операции. |
| GOV-01 | P0 / CORE-01 | Матрица применимости Меркурий, Честный знак, ЕГАИС, ККТ, ЭДО; официальные API, sandbox и сверки. |
| FLOW-01 | P2 / CORE-01 | Версионированные trigger/condition/action, dry-run, согласования, лимиты, idempotency и аудит. |
| AI-01 | P2 / BI-01 | Ассистенты финансов, склада, кухни, маркетинга, доставки, поддержки, игр; read-only, источники, ACL, защита от prompt injection, подтверждение действий. |
| IOT-01 | P2 / WMS-01 | Весы, температура, кислород, калибровка, пороги, история и уведомления. |
| DOC-01 | P1 / CORE-01 | Документы, версии, согласование, ACL, архив, сроки хранения, ЭДО. |
| MAIL-01 | P0 / SEC-01 | Самостоятельный mail server, DNS, TLS, PTR, SPF/DKIM/DMARC, backup/restore, no-open-relay. BLOCKED до проверки домена и IP. |
| MAIL-02 | P1 / MAIL-01 | Mail Center ERP: ящики, алиасы, квоты, папки, поиск, цепочки, вложения, черновики, общие ящики, делегирование, подписи, аудит. |
| MAIL-03 | P0 / MAIL-01, AUTH-01 | Подтверждение email, reset, уведомления, чеки; durable outbox, worker, хешированные одноразовые токены, expiry, rate limits, нейтральные ответы, ambiguous state. |
| MAIL-04 | P1 / MAIL-02 | Рассылки по согласию, сегменты, preview, лимиты, отписка, suppression, bounce/complaint, аналитика. |
| MAIL-05 | P1 / MAIL-01 | TLS-only SMTP transport, opt-in, env secrets, unit tests; IMPLEMENTED в feature branch, NOT_VERIFIED до тестов. |

### Почтовая архитектура
Кандидат Stalwart, документация https://www.stalwart.email/docs/install/requirements/ и https://stalw.art/docs/install/security/; альтернативы Postfix+Dovecot, mailcow, docker-mailserver. Перед установкой проверить актуальный релиз, LICENSE, бесплатные функции, ресурсы и зависимости. MTA отдельно от Flask; SMTP 465/587 TLS для транзакций, JMAP/IMAP для ящиков, scoped admin API после проверки разрешений. Не давать ERP root admin. Mail Center — основной рабочий интерфейс; админка управляет ящиками, правами, алиасами, квотами, очередью, DNS/TLS, backup и журналом. HTML sanitization, проверка вложений, блокировка remote images, защита IDOR/SSRF. Отдельные потоки transactional и marketing. Предлагаемые адреса info, orders, support, partners, accounting, no-reply, postmaster, abuse; утвердить владельцем.
Публичный mail host требует статический IP, PTR, входящий/исходящий 25, MX, DNS-only A/AAAA; обычный Cloudflare HTTP Tunnel не заменяет SMTP. Проверить CGNAT/ISP, не использовать незарегистрированный production домен. Если домашняя сеть не подходит, отдельно согласовать хост или relay. Бесплатная лицензия не гарантирует нулевые расходы. Не менять DNS и не отправлять реальные письма до приёмки.
Первая реализация mail_transport.py и tests/test_mail_transport.py. Включение через RAKOVAR_MAIL_ENABLED=1, RAKOVAR_MAIL_HOST, RAKOVAR_MAIL_PORT=465, RAKOVAR_MAIL_USERNAME, RAKOVAR_MAIL_PASSWORD, RAKOVAR_MAIL_SENDER. Не хранить секреты в Git. Модуль не подключён к Flask; следующий этап durable outbox и worker. SMTP accepted не равно delivered; неоднозначный результат после DATA не повторять вслепую.
### Источники дополнительного исследования
https://github.com/frappe/hrms, https://github.com/Dolibarr/dolibarr, https://github.com/tryton/tryton, https://github.com/apache/superset, https://github.com/metabase/metabase, https://github.com/node-red/node-red, https://github.com/n8n-io/n8n, https://github.com/zammad/zammad, https://github.com/documenso/documenso, https://github.com/paperless-ngx/paperless-ngx, https://github.com/louislam/uptime-kuma, https://github.com/open-telemetry, https://github.com/thingsboard/thingsboard. Все кандидаты NOT_VERIFIED.
### Аудит
Изучены определения функций app.py, shop.py, storage.py, staff_auth.py, connections.py, static/shop-admin.js и README. Базовые заказы, склад, роли, интеграции и legacy бонусы подтверждены на уровне исходников; полный аудит дерева, миграций, локального HEAD и runtime остаётся AUD-01. Новая ERP не должна обходить текущие транзакции и ACL.


---
## Source snapshot: docs/COURIER_ANDROID_MASTER.md
Blob: cfe264d7d98ea70ef47c7cdf8ec12816e76b7066

# RAKOVAR Delivery — Android / ERP / web
Status DESIGNED except pure delivery_policy.py IMPLEMENTED, tests not executed. Existing local courier capabilities must be reconciled before replacing anything.
## Roles and screens
Admin creates staff courier identity, temporary one-use activation, device sessions, revoke, vehicle, capacity, zones, shift calendar, pay-plan version and permissions. No shared administrator passwords. Courier app: login, shift, task offers, queue, pickup checklist, route, address and safe contact, arrival, payment, proof, incident, earnings, settings. Large accessible controls, dark/light modes, no typing while moving. Dispatcher: map, job queue, shifts, workload, assignment/reassignment, late alerts, incidents, payment exceptions, settlement, audit. Customer web: order timeline, current courier ETA/accuracy, scoped chat, payment button and receipt. Customer app later shares API.
## Assignment
State machine offered -> accepted -> pickup_ready -> picked_up -> en_route -> arrived -> awaiting_payment -> delivered; exception/cancel/return paths. One active assignment per order, atomic CAS version, no reassignment after pickup without explicit custody transfer. Manual or ranked suggestion by eligibility, shift, capacity, vehicle, zone, route ETA, food constraints, workload and SLA; dispatcher approval initially. Never use proximity alone. VROOM/OSRM optional later. No location collection outside explicit active delivery; dispatcher sees availability via shift state outside delivery.
## Chat
Customer/assigned courier only after en_route and until terminal delivery state, assignment revoke or return. Before that customer contacts operator. Read-only history after closure subject to retention; no public phone numbers, other customers' data or private locations. Staff support access scoped and audited. Rate limits, plain text, report/block, no payment links supplied by users, no chat while driver moving. Dispatcher channel separately available during shift. Notification without sensitive content.
## GPS
Native Kotlin Android, foreground service type location started by visible user action with persistent notification and stop; precise/approximate permissions and denial UX. Prefer fused provider with platform LocationManager fallback for devices without GMS. Target sample 3–5s moving, upload 5–10s, stationary 30–60s, adaptive after field tests; accuracy radius, captured/received time, monotonically increasing sequence per device assignment, HTTPS, bounded encrypted offline queue; reject stale/replay/future coordinates, do not replace newer position with old. Customer only next active stop, no other stops, latest point and accuracy, stale after 30s and offline after 120s proposed. Never invent path or precision. Map provider terms, Russia availability and tile hosting to verify. ETA route based, confidence and traffic optional. Field test urban/outside, tunnels, screen off, process death, no network, battery, GMS/non-GMS, permissions. No stealth tracking.
## Payment at door
Immutable customer-accepted invoice revision in minor units. Modes prepaid, online_at_door, cash, terminal. At arrival server enables customer-owned checkout; courier may show link/QR to official order page but cannot set online paid. Server creates one provider payment per invoice attempt with idempotence; webhook triggers authenticated provider GET, match payment id, merchant context, invoice revision, amount/currency/status; handle duplicates, out-of-order, cancellation, refund, timeout. Do not trust redirect or screenshot. State pending blocks handover; no connectivity blocks online completion; offer authorized alternative method only after reconciling pending attempt to avoid double charge. Cash requires recorded receipt and cash settlement; terminal requires verified settlement integration or reviewed evidence, never pretend online success. Zero invoices require explicit server settlement. Proof OTP single use (hashed, attempt-limited), customer confirmation or authorized audited exception, no bypass of payment gate. Completion atomic with stock/order state, settlement and compensation event. Fiscal receipts/54-FZ and refund workflow reviewed separately. No actual payment credentials or live operations.
## Compensation
Versioned plan per courier and effective date: base salary per period, hourly approved shift minutes, fixed per completed eligible order, percentage in basis points on defined eligible net sales, distance allowance, zone/peak bonuses, tips separately, minimum guarantees, manual adjustments with reason and dual approval. Never retroactively rewrite plan. Unique accrual per delivery/plan/component; cancellations, returns and refunds compensating events not destructive edits; no arbitrary fines. Gross accrual ledger, period closing, preview, approval, export payroll; taxes and employment classification handled by accountant. Fixed salary not repeated per delivery. Cash received is business liability, not earnings.
## API and data
Reuse existing entities after local audit. Proposed courier profiles, shifts, device sessions, delivery assignments/events, location latest/history, conversation/messages, invoice revisions/payment attempts, proof challenges, compensation plans/accruals/periods. Versioned endpoints /api/courier/v1/me, shifts, assignments, transition, location, chat, proof, earnings; /api/admin/delivery/*; /api/store/orders/{id}/delivery, chat, payment; provider webhook. Separate tokens with scope, revocation, rate limits, row ownership on every access, transaction and CAS, no PII in logs. Database additive migration only after checking current migrations.
## Release gates
P0 existing local reconciliation; invoice acceptance; assignment+auth; payment settlement+handover; Android foreground GPS; customer ACL; chat; payroll ledger. P1 dispatch optimization, ETA, maps, UI polish, incident and analytics. Test IDOR, reassignment, duplicate payments, refund race, offline replay, stock and order regression, OTP brute force, payout duplication, rounding, APK signing and install on physical devices. No production deployment or APK claim before build/install.
## References checked 2026-11-28
https://support.onfleet.com/hc/en-us/article_attachments/360056385112/Driver_Quick_Start.pdf — driver assignment, masked contact, proof.
https://github.com/VROOM-Project/vroom — optimization with capacities/time windows.
https://developer.android.com/develop/sensors-and-location/location/permissions — foreground location.
https://yookassa.ru/developers/using-api/webhooks — provider state verification.
https://yookassa.ru/developers/using-api/interaction-format — idempotency.
No third-party source imported. Licenses and pinned versions to assess before adoption.

## Accounting reports — configurable periods
ERP Couriers > Accruals and accounting. Separate permissions payroll.read, payroll.export, payroll.approve; courier sees own accruals only. Arbitrary inclusive calendar date range in Europe/Moscow, converted to half-open UTC interval; presets week/month/quarter/year and custom. Filters courier, team, location, employment category, plan, accrual type, approval/payment status. Separate accrual date and settlement date reports. Gross base salary prorating only per approved plan/calendar; hourly approved minutes, eligible deliveries, commission base and basis points, mileage, bonuses, tips, adjustments, reversals; cash collections and remittance separate from earnings. Opening/closing payable, paid amount and outstanding balance from settlement ledger. Do not infer taxes/net pay without accountant-approved payroll integration.
Summary per employee plus detailed rows with event ID, order/shift reference, date, plan version, quantity/rate/base, amount in integer kopecks, approval and reversal references. No customer contacts or GPS in exports. XLSX summary/detail/reconciliation sheets, UTF-8 CSV with formula-injection protection, printable PDF, configurable 1C exchange mapping approved by accountant. Preview, totals reconciliation, export audit, immutable approved snapshot with ID, date range, filters, generation time, creator, currency, ledger cutoff and version; subsequent corrections via supplemental report, not overwrite. Draft report for any period, approval/closing separate; overlapping reports must never create duplicate payroll accruals. Export access checked server-side, no public links. Acceptance: arbitrary dates, timezone boundaries, leap day, mid-period tariff changes, partial shifts, refunds after close, duplicate events, zero activity, restricted access, XLSX/CSV/PDF totals equal ledger, 1C test import. Status DESIGNED; no UI/export endpoint implemented yet.


---
## Source snapshot: docs/CROSS_PLATFORM_MASTER.md
Blob: 5d157b972f935782a7eaf0162f16e3ae24981a31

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


---
## Source snapshot: docs/CUSTOMER_JOURNEY_DELIVERY.md
Blob: 03ce870e3839d456c8f44539d734850832a3e560

# Customer journey & delivery — 2026-11-28
Baseline: inspected main app.py, shop.py, account.html and master spec. Existing checkout quote, delivery thresholds, status history and notices observed. Courier assignment/GPS reported by owner but local version unavailable; preserve and reconcile before integrating. No production deployment.
## Customer journey
| ID | Priority | Acceptance |
|---|---|---|
| CJ-01 | P1 | Campaign landing with attribution and consent; no invented offers; mobile CTA and delivery terms |
| CJ-02 | P1 | Search, filters, actual photos, size and weight, dietary info, budget/occasion recommendations |
| CJ-03 | P0 | Server quote, transparent fees, guest checkout, address validation, accessible errors, no forced upsells |
| CJ-04 | P0 | Estimated weight then operator revision, customer acceptance, immutable invoice revision, payment reconciliation |
| CJ-05 | P0 | Account order timeline, scoped chat, receipt, status notifications, pickup/delivery distinction |
| CJ-06 | P1 | Reorder with current prices and availability, favorites, consented reminders, partner rewards without bonus rubles |
| CJ-07 | P1 | Funnel events deduplicated by event ID, campaign attribution, conversion and retention cohorts, no PII in analytics |
## Courier
| ID | Priority | Dependencies | Acceptance |
|---|---|---|---|
| DEL-03 | P0 | Local reconciliation, DEL-02 | Preserve courier roles and assignment APIs; document state transitions, ownership, concurrency and revoke |
| DEL-04 | P0 | DEL-03 | Android authenticated app: shift, assigned jobs, pickup, navigation, delivery confirmation, incident reporting, offline queue |
| DEL-05 | P0 | DEL-03 | Location ingest scoped to active assignment; timestamp, accuracy, sequence, replay and rate limits; server receipt time; stale indicator |
| DEL-06 | P0 | DEL-05 | Customer sees only own active delivery, dispatcher sees authorized fleet, no cross-order leakage; stop sharing at completion/reassignment |
| DEL-07 | P1 | DEL-05 | Provider-neutral map and ETA; traffic-aware route if available, uncertainty and last update; no fabricated ETA |
| DEL-08 | P1 | DEL-04 | Dispatcher assignment board, workload, exceptions, reassign with audit, proof of delivery, COD reconciliation |
| DEL-09 | P0 | DEL-04..06 | Android foreground location service with persistent notification and explicit start/stop, permission denial handling, screen-off and network tests |
| DEL-10 | P0 | DEL-05..06 | Retention policy, legal review, least privilege, access audit, deletion, no tracking outside active delivery |
## Architecture
Prefer native Kotlin Android with foreground location service; evaluate existing Android app before choosing stack. HTTPS authenticated API; short-lived revocable device session, Android Keystore, no embedded secrets. Location cadence proposed 10–15 seconds moving, 30–60 stationary, configurable after battery tests. Offline bounded queue, deduplicate sequence per assignment/device; reject future/old points and mark stale rather than animate fictitious movement. Customer reads current location via authorized order endpoint, polling initially; dispatcher uses scoped fleet endpoint. Never expose courier home/shift-only location or other customer addresses. Map provider and commercial terms pending. ETA computed from routing provider and marked estimate. Proof of delivery via one-time code or authorized exception; do not require photo of customer. GPS spoofing signals are not proof of fraud. Retention proposal latest point only for customer, short operational history for authorized staff subject to legal approval. No background location permission unless necessary and reviewed; start service while app visible. Android/iOS differences require separate tests.
## Tests
Ownership/IDOR, revoked session, reassignment, duplicate/out-of-order points, invalid coordinates, stale location, offline replay, completion race, COD, permissions, battery and screen-off, accessibility and mobile browser, existing checkout and courier regression. No APK or runtime integration in this documentation commit.


---
## Source snapshot: docs/GAME_HUB_AUDIT.md
Blob: 1f49426f832c487874959b41b7b9c74e181aef95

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


---
## Source snapshot: docs/VISUAL_SYSTEM.md
Blob: 094bc06a15cd7d93e2c0d84c058362083a05e284

# Visual system — 2026-11-28
Baseline main: app.css green tokens, brand-refresh.css warm overrides, meeting.css opaque sections, storefront.html hero image, admin settings lacked global background. Local PC version not inspected.
Implemented: scoped full viewport fixed scene, warm fallback, transparent major sections, media-backed site_background setting with strict /media/<32 hex> validation and existence check, existing settings.write/CSRF path, native anchor scroll, one-shot section entrances, hover and reduced-motion support. Existing media upload limit 2 MB. No external scripts/assets imported.
Admin: upload through existing catalog media library (catalog.write), copy /media/... into site settings (settings.write); blank restores gradient. Direct upload/preview and independent mobile art pending.
Acceptance: 360/390/768/1440 widths; scroll top/middle/bottom with image visible; invalid URL rejected; nonexistent media rejected; reset; RBAC/CSRF; keyboard navigation, reduced motion, cart/dialog and nested scroll regression; contrast WCAG AA; no horizontal overflow; LCP <=2.5s, INP <=200ms, CLS <=0.1 at p75 field data when available. Browser and server tests pending.
Roadmap: asset inventory from owner PC, provenance and rights; desktop/mobile crop and focal point; responsive AVIF/WebP pipeline, scene presets, opacity/overlay controls, preview and publish/rollback; motion tokens, carousel, cart and builder microinteractions, skeletons, accessible mobile navigation, game art, account pages. Evaluate Lenis, GSAP, Motion only after profiling and license review; do not hijack scrolling. Existing hero photo remains independent. No production deploy.


---
## Source snapshot: docs/WEBSITE_RELEASE_GATE.md
Blob: 793e795487a846a13e75c671e1501af8dce7ce6c

# Website-first release gate
Android courier app deferred until web storefront, order flow, ERP and delivery API accepted. Preserve all existing features, local-only assets, order data, configuration and integrations; do not reset local checkout to GitHub. Reconcile local Git HEAD, dirty files, database and media backup before merge/deploy.
Integration branch incorporates contents of visual, mail, games and customer journey branches; original branches remain. Practice games link added without enabling material rewards. Mail transport standalone. No production DB changes.
P0 acceptance: local baseline inventory and regression; background full viewport + mobile art; actual catalog prices/photos; server authoritative quote, weight revision and acceptance, invoice/payment sandbox, account order timeline/chat; existing courier assignment/tracking reconciliation; authorization, CSRF, IDOR, backups and restore; remove bonus rubles only via approved compatible migration.
P1: responsive navigation, cart and builder microinteractions, asset inventory, theme preview/rollback, game art and server progress, partner entitlements, CRM funnel, ERP modules, Mail Center.
Performance targets p75 LCP <=2.5s, INP <=200ms, CLS <=0.1; browser test widths 360/390/768/1440, reduced motion, keyboard, contrast, no layout shift. Source https://web.dev/articles/defining-core-web-vitals-thresholds.
Release requires browser screenshots, SQLite/Postgres tests, payment sandbox, data backup restore drill and owner approval. No claims of tested functionality without recorded results. No Android APK in this phase.

