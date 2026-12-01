---
name: dotnet10-migration
description: "Мигрирует приложения и библиотеки с предыдущих версий .NET на .NET 10. Использовать при запросах «обнови .NET 5/6/7/8/9 до .NET 10», «обнови .NET Core до .NET 10», «мигрируй netstandard на .NET 10», «обнови TargetFramework» или при подготовке плана такой миграции."
---

# Миграция проектов на .NET 10

Переводи проект на `net10.0` только после определения его типа и требований
потребителей. Для приложений обычно меняют TFM на `net10.0`; для библиотек
совместимость с .NET Framework, Unity и другими платформами может требовать
сохранения `netstandard` или multi-targeting. Не считай замену строки TFM
завершённой миграцией.

## 1. Инвентаризируй решение и зафиксируй исходное состояние

1. Проверь `git status`; не перезаписывай и не откатывай существующие изменения.
   Не создавай commit/push без прямой просьбы.
2. Найди все проекты решения, включая тесты, инструменты, shared projects и
   проекты, которые подключаются через `ProjectReference`. Сверь значения
   `TargetFramework`/`TargetFrameworks`, `<LangVersion>` и `<Nullable>` в проектах
   и `Directory.Build.props`/`Directory.Build.targets`; проверь
   `Directory.Packages.props`, `global.json`, `NuGet.config`, `.config/dotnet-tools.json`
   и lock-файлы. Устаревший `<LangVersion>` может ограничить язык относительно
   версии, задаваемой новым TFM. Убирай или меняй его только после проверки всех
   target frameworks и требований проекта; не используй `latest` как замену
   предсказуемой версии. Сохраняй намеренную настройку `<Nullable>` и учитывай
   nullable warnings при оценке миграции.
3. Определи, какие проекты являются запускаемыми приложениями, тестами,
   библиотеками или NuGet-пакетами. Для библиотек выясни реальные целевые
   платформы потребителей и обязательные контракты поддержки; не угадывай их по
   одному текущему TFM.
4. Проверь используемые SDK и runtime (`dotnet --info`, `dotnet --list-sdks`),
   способ публикации и развёртывания, CI, Docker/контейнерные образы, скрипты,
   IDE/workloads, нативные зависимости, архитектуры и операционные системы.
5. Запусти доступные исходные restore/build/test и запиши существующие ошибки,
   предупреждения и неподдерживаемые проверки. Не приписывай миграции проблемы,
   которые были до неё.

Если инструменты доступны, сначала можно выполнить оценку через GitHub Copilot
upgrade. Это необязательный помощник, не источник истины: проверяй его план,
изменения и совместимость по проекту и актуальным официальным руководствам.
Не требуй установки агента, расширения или платных инструментов ради миграции.

## 2. Выбери целевой TFM

### Приложения на предыдущих версиях .NET / .NET Core

Для приложений на .NET 5–9, которые должны работать на .NET 10, целевой TFM —
`net10.0`; переход можно выполнять напрямую, промежуточный TFM не требуется.
Для более ранних версий .NET Core определи поддерживаемый путь миграции по
актуальным руководствам Microsoft и типу проекта.
Для специальных приложений используй правильный TFM и workload по документации
соответствующего стека (например, Windows-specific TFM для desktop, либо
поддерживаемый TFM/модель для MAUI и Azure Functions). Не переводить проекты
механически в `net10.0`, если тип приложения требует иного.

Изучи релевантные breaking changes для исходной версии и каждой последующей
major-версии до 10, а также руководства конкретных стеков и пакетов. Не вводи
промежуточные целевые версии автоматически; промежуточный шаг допустим только
при конкретном подтверждённом ограничении, с объяснением причины.

### Библиотеки на .NET Standard

У .NET Standard нет версии 10; не создавай TFM наподобие `netstandard10.0`.
Начиная с .NET 5, .NET Standard в большинстве новых сценариев не нужен, но
изменение TFM библиотеки — это изменение её контракта для потребителей, а не
простое техническое обновление.

| Требования потребителей | Подход |
| --- | --- |
| Только приложения на .NET 10 и новее; ограничение старых платформ приемлемо | Перевести библиотеку на `net10.0`. |
| Одновременно .NET 10 и .NET Framework либо платформы, которым нужен общий API-контракт | Рассмотреть `net10.0;netstandard2.0`. Убедиться, что зависимости поддерживают оба TFM. |
| Потребители уже используют `netstandard2.0`, и их нельзя обновить | Сохранить `netstandard2.0`; при необходимости добавить `net10.0` как дополнительный target. |
| Текущий TFM `netstandard1.x` или `netstandard2.1` | Не заменять наугад. Составить список потребителей и проверить совместимость API и пакетов. Переход на `netstandard2.0` может исключить платформы, которые поддерживали только старый 1.x; `netstandard2.1` не поддерживается .NET Framework. |
| Неизвестны версии/платформы потребителей опубликованного пакета | Считать совместимость обязательной до подтверждения обратного; не удалять старые TFM в рамках молчаливого обновления. |

`netstandard2.0` поддерживается .NET Framework 4.6.1+, но при возможности
потребления из .NET Framework учитывай рекомендации Microsoft по более новым
целям .NET Framework и проверь проект на реальных целевых runtime. Совместимость
TFM при восстановлении пакетов сама по себе не доказывает runtime-совместимость.
Если библиотеке нужны платформенные API, выбирай multi-targeting и аккуратное
ветвление по TFM вместо потери общего target. Меняй контракт пакета только с
явным указанием затронутых потребителей и последствий.

## 3. Составь план изменений по всему контуру

До правок перечисли поверхности, которые нужно обновить:

- TFM всех согласованных проектов, включая тесты и внутренние инструменты;
- установленный .NET 10 SDK и `global.json`, если SDK закреплён;
- NuGet-пакеты и централизованное управление версиями;
- CI runners/images, Dockerfile, базовые build/runtime images, release и deploy
  конфигурацию;
- локальные скрипты, launch profiles, документацию и проверки, где зашиты старые
  версии SDK/runtime;
- workloads, RID, архитектуры и специфичные настройки publish/trim/AOT, если они
  используются.

Для контейнеризированных ASP.NET Core приложений сравни старый и новый базовые
образы и фактическую конфигурацию запуска. В официальных Linux-образах .NET 8+
порт ASP.NET Core по умолчанию изменился с 80 на 8080; проверь `ASPNETCORE_HTTP_PORTS`
(или явно заданный `ASPNETCORE_URLS`), `EXPOSE`, port mapping, reverse proxy и
порты Kubernetes Service, liveness/readiness probes и health checks. Приложения,
использующие старый `WebHost.CreateDefaultBuilder`, могут не учитывать
`ASPNETCORE_HTTP_PORTS` — проверь фактический listener, а не только переменную.
В Linux-образах .NET 8+ также появился пользователь `app`, но он не включается
автоматически: если Dockerfile переводится на `USER app`, проверь доступ к файлам,
каталогам записи, сертификатам и портам. На Linux непривилегированный пользователь
обычно не может слушать порт ниже 1024 без дополнительных полномочий.

Инвентаризируй прямые **и транзитивные** NuGet-пакеты во всех проектах:
`PackageReference`, `packages.config`, `Directory.Packages.props`, lock-файлы,
central/transitive pinning, локальные и приватные источники пакетов. Составь
план для всего набора зависимостей, а не только для пакетов, чьи ошибки проявились
при сборке: совместимость с новым TFM не гарантирует поддержку .NET 10 или
совместимость пакетов друг с другом.

Для каждого пакета проверь актуальные целевые framework, поддерживаемые версии,
release notes и breaking changes на NuGet и в официальной документации
поставщика. Особенно проверь:

- **EF Core**: согласуй версию EF Core runtime, всех `Microsoft.EntityFrameworkCore.*`
  пакетов, database provider (например, SQL Server/Npgsql/SQLite), `Design`,
  `Tools` и `dotnet-ef`. Обычно эти компоненты должны быть на совместимой версии
  одной major-линейки; проверь матрицу поддержки конкретного provider — он может
  отставать от EF Core или не поддерживать выбранную версию. Не обновляй только
  `TargetFramework` или только EF Core, не смешивай major-версии без явного
  обоснования. Изучи breaking changes, изменения модели/миграций и SQL конкретной
  версии.
- **Пакеты Microsoft**: `Microsoft.AspNetCore.*`, `Microsoft.Extensions.*`,
  `System.*`, SDK/build targets, analyzers и source generators. Согласуй версии
  внутри связанных семейств и с target framework. Не добавляй отдельную ссылку
  на пакет, уже предоставляемый shared framework, и не повышай каждый `System.*`
  автоматически: проверь, нужен ли он проекту и какая версия действительно
  совместима.
- **Остальные системные и инфраструктурные библиотеки**: драйверы БД и
  messaging, logging, configuration, authentication/identity, serialization,
  HTTP clients, caching, mapping/validation, testing, mocking и генераторы кода.
  Проверяй runtime-пакеты вместе с их extensions/providers, адаптерами и
  design-time tools; несовместимый соседний пакет может ломать restore, запуск
  или публикацию даже при успешной компиляции.

Обновляй нужные пакеты согласованными группами, а не без разбора до `latest`.
Если поддерживаемая версия недоступна, проект не может безопасно перейти на
совместимый набор или обновление меняет контракт/поведение, зафиксируй блокер и
предложи варианты; не подменяй пакет и не удаляй функциональность молча. После
обновления проверь фактически разрешённый граф зависимостей, предупреждения
NuGet, advisories, lock files и повторяемость restore. Сохраняй принятые в
репозитории правила pinning и central package management.

## 4. Выполни миграцию итеративно

1. Обнови выбранные TFM и необходимые настройки SDK/workload.
2. Выполни restore и сборку. Исправляй ошибки компиляции по существу; для новых
   предупреждений разберись, относится ли оно к реальной проблеме. Не глуши
   пачкой analyzers, nullable, warnings-as-errors или несовместимые API.
3. Прочитай breaking changes для `.NET 6`, `.NET 7`, `.NET 8`, `.NET 9` и
   `.NET 10` в тех областях, которые реально использует проект. Для ASP.NET Core,
   EF Core, MAUI, desktop, Azure Functions, контейнеров, SDK/MSBuild и внешних
   пакетов изучи их отдельные migration/breaking-changes руководства и путь от
   установленной версии.
4. Проверь изменения поведения и конфигурации, не ограничиваясь компиляцией:
   сериализация и nullability, HTTP/TLS/networking, DI/hosting, логирование,
   обработка сигналов, файловая система/криптография, globalization, trimming,
   single-file/AOT, контейнерные образы и publish defaults — только там, где это
   применимо проекту.
5. Проверь обновлённый набор runtime- и служебных пакетов и их фактические версии
   после restore. Для EF Core обнови согласованно runtime/provider/tools/design,
   проверь миграции, модель и сгенерированный SQL. Не выполняй миграции или
   destructive-команды против production. Для multi-targeted проектов укажи
   `--framework` в командах `dotnet ef`, если этого требует используемая версия
   инструмента. Проверь локальный манифест `.config/dotnet-tools.json` и сравни
   версию `dotnet-ef` с выбранными версиями EF Core и
   `Microsoft.EntityFrameworkCore.Design`. Если инструмент уже закреплён локально,
   обнови его до совместимой версии и восстанови инструменты:

   ```sh
   dotnet tool update dotnet-ef --version <compatible-version>
   dotnet tool restore
   ```

   Если проект использует глобальный инструмент вместо локального манифеста:

   ```sh
   dotnet tool update --global dotnet-ef --version <compatible-version>
   ```

   Не обновляй инструмент до `latest` вслепую: выбери версию, совместимую с
   EF Core и `Design` в проекте, и проверь `dotnet ef --version`.
6. После каждого логического блока повторяй узкие build/tests; не смешивай
   несвязанный рефакторинг, замену библиотек или архитектурную модернизацию с
   обязательными для .NET 10 исправлениями.

## 5. Проверь результат на целевых сценариях

Выполни команды, соответствующие репозиторию; если проект использует solution,
соблюдай его обычный способ запуска проверок:

```sh
dotnet --info
dotnet restore <solution-or-project>
dotnet build <solution-or-project> --no-restore
dotnet test <solution-or-project> --no-build
```

Для библиотек проверь сборку **каждого** TFM и, когда пакет публикуется,
содержимое `.nupkg` и выбор правильного asset в sample/test потребителях:
старейший обязательный target и `net10.0`. Проверь API/поведенческую
совместимость публичного API, если пакет уже используется извне.

Для приложений проверь предусмотренные проектом интеграционные/e2e тесты,
`dotnet publish` с фактическими RID/настройками и контейнерную сборку, если она
используется. Проверь запуск опубликованного артефакта на целевом .NET 10 runtime,
конфигурацию окружения, health checks и критичные пользовательские сценарии.
Проверяй все затронутые CI/deploy-этапы; локальный build не доказывает, что
производственный образ или runtime обновлены.

Не делай вывод «миграция завершена», если не проверены обязательные targets,
тесты, публикация или потребители. Если окружение, workload, секрет или внешний
сервис недоступны, назови конкретно непроверенную часть и не выдавай её за
успешную.

## Завершение

Сообщи кратко:

- какие проекты и TFM изменены;
- для библиотек — почему выбран `net10.0`, сохранён `netstandard` или применён
  multi-targeting, а также какие потребители остаются поддержанными;
- существенные изменения API/поведения, зависимостей, CI/deploy и настройки SDK;
- точные команды проверок и их результаты;
- непроверенные сценарии и риски совместимости.

Не создавай commit/push и не выполняй production deployment без прямой просьбы.

## Официальные руководства

Проверяй актуальные версии этих документов в начале миграции; ссылки на
breaking changes и рекомендации могут обновляться:

- [Upgrade to a new .NET version](https://learn.microsoft.com/dotnet/core/install/upgrade)
- [Breaking changes in .NET 10](https://learn.microsoft.com/dotnet/core/compatibility/10)
- [Breaking changes by .NET version](https://learn.microsoft.com/dotnet/core/compatibility/breaking-changes)
- [ASP.NET Core migration guides](https://learn.microsoft.com/aspnet/core/migration/)
- [Breaking changes in ASP.NET Core 10](https://learn.microsoft.com/aspnet/core/breaking-changes/10/overview)
- [Breaking changes in EF Core 10](https://learn.microsoft.com/ef/core/what-is-new/ef-core-10.0/breaking-changes)
- [EF Core CLI tools](https://learn.microsoft.com/ef/core/cli/dotnet)
- [C# language versioning](https://learn.microsoft.com/dotnet/csharp/language-reference/language-versioning)
- [Default ASP.NET Core container port changed to 8080](https://learn.microsoft.com/dotnet/core/compatibility/containers/8.0/aspnet-port)
- [Non-root `app` user in .NET Linux images](https://learn.microsoft.com/dotnet/core/compatibility/containers/8.0/app-user)
- [.NET Standard overview](https://learn.microsoft.com/dotnet/standard/net-standard)
- [Cross-platform targeting for .NET libraries](https://learn.microsoft.com/dotnet/standard/library-guidance/cross-platform-targeting)
- [GitHub Copilot upgrade overview](https://learn.microsoft.com/dotnet/core/porting/github-copilot-upgrade/overview)
