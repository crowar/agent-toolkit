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
  backend, веб- и мобильных проектов в часах и человеко-днях. Навык разбивает
  задачу на подзадачи, указывает исполнителей и объясняет влияние архитектуры.
  По умолчанию выводит таблицу для **Middle**. По запросу сравнивает грейды
  и возвращает JSON с числовыми итогами для записи в БД.

  `npx skills add https://github.com/crowar/agent-toolkit --skill estimate-effort`

<details>
<summary>Как использовать estimate-effort и сохранить оценку в БД</summary>

Чтобы проверить версию из текущей ветки, выполните команду в корне репозитория.
Она установит навык глобально для трёх указанных агентов.

```bash
npx skills add ./skills/estimate-effort --agent codex claude-code github-copilot --global
```

В [каталоге 0.6](skills/estimate-effort/references/catalog.tsv) 100 видов работ,
включая API, интеграции, очереди, авторизацию, SQL и NoSQL, миграции Code First,
логирование, метрики, OpenTelemetry, unit-тесты и обновления библиотек и SDK.
Если доступен код, агент [проверяет архитектуру проекта](skills/estimate-effort/references/architecture.md),
ищет готовые решения и выделяет изменения, которые потребуются в других модулях.

**Пример запроса агенту**

> Оцени только разработку простого GET-метода по образцу и добавление одного
> счётчика. Данные уже доступны, экспорт метрик настроен. Сравни Junior, Middle
> и Senior. Верни JSON с подзадачами и общим итогом.

**Расчёт по кодам каталога**

Обе команды выполняются из корня репозитория. Первая выводит таблицу для Middle,
вторая сравнивает все три грейда в JSON.
Для калькулятора достаточно Python 3 со стандартной библиотекой.

```bash
python3 skills/estimate-effort/scripts/estimate.py API1 MON1
python3 skills/estimate-effort/scripts/estimate.py API1 MON1 --grade all --json
```

В примере базовая оценка для Middle равна 6 ч (4 ч за метод и 2 ч за счётчик).
При восьмичасовом рабочем дне это 0,75 чел.-дн. Варианты Junior (×1,25)
и Senior (×0,9) дают 7,5 и 5,4 ч соответственно. При `--grade all` основным
остаётся итог Middle. Часы каталога и [коэффициенты грейдов](skills/estimate-effort/references/grades.json)
служат стартовыми ориентирами. Их стоит сверить с фактическими затратами команды.

**Фрагмент JSON с общим итогом**

```json
{
  "grade": "middle",
  "scenarios": ["low", "base", "high"],
  "total": {
    "hours": [3, 6, 10],
    "person_days": [0.38, 0.75, 1.25],
    "base_hours": 6,
    "base_person_days": 0.75
  }
}
```

Для числовых колонок БД используйте `total.base_hours` и `total.base_person_days`.
Те же поля есть в `subtasks[].total` для каждой подзадачи и в `grade_comparison`
для каждого варианта. Массивы сохраняют минимум, базу и максимум.
[Полный пример и параметры расчёта](skills/estimate-effort/references/grades-and-output.md).

</details>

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
