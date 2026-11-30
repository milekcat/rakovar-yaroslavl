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
