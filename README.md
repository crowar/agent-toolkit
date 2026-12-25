# Agent Toolkit

Коллекция переносимых навыков и инструментов для AI-агентов.
Навыки этого набора хранятся в `skills/<skill-name>/` и содержат `SKILL.md`
с инструкциями и ресурсами. `npx skills add` устанавливает именно навыки.

## Установка навыков

Для установки нужны Node.js, npm и `npx`. Установить `npx skills` отдельно не нужно:
`npx` скачает и запустит CLI `skills` при первом вызове. Проверьте, что Node.js и
`npx` доступны:

```bash
node --version
npx --version
```

Если команды отсутствуют, установите актуальную LTS-версию
[Node.js](https://nodejs.org/), в комплект которой входят npm и `npx`.

Установка выбранного навыка из GitHub:

```bash
npx skills add https://github.com/crowar/agent-toolkit --skill presentations
```

CLI предложит выбрать агентов и способ установки. По умолчанию установка
проектная; добавьте `--global`, если навык нужен во всех проектах.
Для явного выбора агентов:

```bash
npx skills add https://github.com/crowar/agent-toolkit \
  --skill presentations --agent github-copilot codex claude-code
```

Список доступных навыков без установки:

```bash
npx skills add https://github.com/crowar/agent-toolkit --list
```

Для установки другого навыка укажите его значение `name` из `SKILL.md`.
Отдельный npm-пакет и публикация в npm не требуются.
Установка навыка копирует инструкции и ресурсы, но не устанавливает Python,
Python-зависимости и авторизацию внешних сервисов.

## Доступные навыки

Ниже приведены навыки по направлению. Ссылка на название ведет на страницу
навыка с подробными инструкциями; команда рядом устанавливает этот навык.

### Технические навыки

#### Планирование разработки

- [estimate-effort](skills/estimate-effort/SKILL.md) — оценка трудоёмкости
  backend, веб- и мобильных проектов. Учитывает архитектуру проекта,
  SQL-скрипты, миграции Code First, NoSQL, метрики мониторинга, логирование,
  unit-тесты, OpenTelemetry, обновление библиотек и миграцию SDK.
  По умолчанию показывает оценку для Middle в часах и человеко-днях.
  По запросу сравнивает Junior, Middle и Senior и выдаёт JSON с подзадачами
  и общим итогом. Для расчёта нужен Python 3 со стандартной библиотекой.
  `npx skills add https://github.com/crowar/agent-toolkit --skill estimate-effort`

#### CI и качество кода

- [fix-ci-failures](skills/fix-ci-failures/SKILL.md) — диагностика GitLab CI,
  unit-тестов, замечаний SonarQube, обсуждений code review и карантина
  зависимостей Nexus / Sonatype IQ с подбором разрешённой совместимой версии.
  `npx skills add https://github.com/crowar/agent-toolkit --skill fix-ci-failures`

#### Наблюдаемость

- [otel-instrumentation](skills/otel-instrumentation/SKILL.md) — OpenTelemetry
  для frontend, mobile, backend, баз данных и брокеров; traces, логи и метрики.
  `npx skills add https://github.com/crowar/agent-toolkit --skill otel-instrumentation`

#### Миграция платформ

- [dotnet10-migration](skills/dotnet10-migration/SKILL.md) — миграция приложений
  .NET 5/8 на .NET 10 и выбор целевых TFM для библиотек .NET Standard.
  `npx skills add https://github.com/crowar/agent-toolkit --skill dotnet10-migration`

### Подготовка контента и презентаций

- [presentations](skills/presentations/SKILL.md) — автономные HTML-презентации
  и перенос анкет в адаптивный формат.
  `npx skills add https://github.com/crowar/agent-toolkit --skill presentations`
