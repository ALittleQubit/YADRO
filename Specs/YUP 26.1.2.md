# YUP 26.1.2 - Yadro User Project Package Index (YUPPI) Specification

| Поле | Значение |
|---|---|
| **YUP ID** | 26.1.2 |
| **Title** | Yadro User Project Package Index (YUPPI) Specification |
| **Version** | 0.3.1-draft |
| **Status** | Proposed (normative) |
| **Author** | CyrOil |
| **Supersedes** | YUP 26.1.2 v0.2.0 (полностью) |
| **Governs** | формат пакета, манифест, резолвер зависимостей, кэш, песочница сборки, workspace, гранулярность верификации, реестр |
| **Constitutional Alignment** | YUP 26.1.3, Articles II.1, II.2, II.3, IV.1, IV.2, VI.4 |
| **Depends on** | 26.1.1 (Core), 26.1.3 (Конституция) |
| **Companion** | 26.1.4 (YadroCMP), 26.1.5 (верификация), 26.1.7 / 26.1.9 (experimental targets) |

## Abstract

Документ определяет YUPPI - официальную систему управления пакетами и дистрибуции YADRO: формат пакета, манифест `main.toml`, алгоритм резолвера, кэш, песочницу сборки, workspace, гранулярность верификации (согласованную с 26.1.5 §10), протокол реестра и supply-chain. Документ нормативен: каждое правило имеет идентификатор и обязано иметь конформанс-тест.

---

## 0. Нормативные соглашения

Термины ОБЯЗАН / ЗАПРЕЩЕНО / ДОЛЖЕН ОТКАЗАТЬ и уровни **SC / PT / RPT** наследуются из 26.1.1 §0. Правила этого документа имеют префиксы: `P-*` (пакет), `M-*` (манифест), `R-*` (резолвер), `C-*` (кэш), `S-*` (песочница), `W-*` (workspace), `K-*` (реестр), `Y-*` (CLI).

---

## 1. Конституционный мандат

| Статья | Механизм |
|---|---|
| II.1 | Явные capabilities, явная доверенная граница, никаких скрытых зависимостей |
| II.2 | Манифест - декларативная конфигурация; `#target`, `#cap`, `#link` в исходниках согласованы с манифестом |
| II.3 | Цена каждой зависимости (рантайм, память, эффекты) видна в манифесте |
| IV.1 | Детерминированный резолвер; воспроизводимые сборки |
| IV.2 | Модулярная верификация: статус функции, а не пакета; `trusted_boundary` |
| VI.4 | Компилятор - страж Конституции; YUPPI - страж supply chain |

---

## 2. Пакет и манифест

### 2.1 Формат пакета

Пакет - директория с расширением `.ymd` (Yadro Module Distribution), содержащая:

```
<name>.ymd/
├── main.toml              # ОБЯЗАТЕЛЬНО: манифест
├── checksum.sha256        # ОБЯЗАТЕЛЬНО: контрольные суммы файлов (не самого манифеста)
├── LICENSE                # ОБЯЗАТЕЛЬНО
├── README.md              # РЕКОМЕНДУЕТСЯ
├── src/                   # исходники; файл = модуль, дерево каталогов = дерево модулей
│   └── main.yad
├── include/               # C/C++ заголовки для FFI
├── bin/<triple>/          # предкомпилированные бинари (опционально)
├── lib/                   # статические библиотеки (опционально)
├── proofs/                # артефакты верификации (.proof)
└── docs/                  # документация
```

### 2.2 Манифест `main.toml`

```toml
[package]
name = "example-module"                 # ASCII, lowercase, hyphens (P-1)
version = "1.2.3"                       # SemVer (P-2)
description = "Example module"
authors = ["Author <email@example.com>"]
license = "MIT OR Apache-2.0"           # SPDX
repository = "https://github.com/user/repo"
documentation = "https://docs.example.com"
keywords = ["networking", "async"]
categories = ["network"]

[build]
targets = ["x86_64-linux", "aarch64-linux", "wasm32-mvp"]
min_yadro = "0.3.0"
max_yadro = "0.4.0"
build_script = "setup.yad"              # опционально
features_default = ["ssl"]

[features]
ssl = []
compression = ["zlib", "lz4"]

[dependencies]
"std-async" = { version = ">=1.0.0, <2.0.0", features = [] }
"crypto-library" = { version = "0.5.2", features = ["aes-256"] }

[requires.system]
libc = ">=2.31"
openssl = ">=3.0.0"

[requires.native]
linux = ["libssl.so.3"]
windows = ["ws2_32.dll"]

[dev-dependencies]
"test-framework" = "0.3.1"

[exports]
modules = ["src/main.yad"]
binaries = ["tools/cli-tool"]
includes = ["include/"]

[compatibility]
yadro = ">=0.3.0"
os = ["linux", "windows", "macos"]
arch = ["x86_64", "aarch64"]
libc = ["glibc>=2.31"]

[security]
signature = "pgp:..."
audited = true
unsafe_operations = ["ffi", "asm"]

[verification]                                # 26.1.5 §10
level = "require"                             # none|check|require|certify
prover = "why3"
prover_version = "1.7.1"
verified_core = ["src/core/**", "src/crypto/**"]
trusted_boundary = ["std::os::fs::read"]

[verification.axioms]
items = ["peano_add_comm"]
```

### 2.3 Правила манифеста

| ID | Правило | Ур. |
|---|---|---|
| M-1 | `name` - ASCII `[a-z0-9-]`, не начинается с `-`, длина 1..64 | SC |
| M-2 | `version` - SemVer 2.0; prerelease-суффиксы допустимы | SC |
| M-3 | `license` - валидный SPDX-выражение | SC |
| M-4 | `min_yadro` / `max_yadro` - валидные SemVer; `max_yadro` ОБЯЗАН быть следующей мажорной версией или выше | SC |
| M-5 | `targets` - каждая цель ОБЯЗАНА быть в capability-матрице 26.1.4 §8.3 | SC |
| M-6 | `features` - ацикличны; `features_default` ⊆ keys(`features`) | SC |
| M-7 | `dependencies` - SemVer-диапазоны; пересечение версий в графе разрешимо (R-3) | SC |
| M-8 | `requires.system` / `requires.native` - ОБЯЗАНЫ соответствовать `#link` в исходниках | SC |
| M-9 | `verification.level` - `none` / `check` / `require` / `certify` | SC |
| M-10 | `verification.verified_core` - пути к модулям/функциям уровня `require`+ | SC |
| M-11 | `verification.trusted_boundary` - список недоказанных контрактов, на которые опирается `verified_core` | SC |
| M-12 | `verification.axioms.items` - все аксиомы, используемые пакетом | SC |
| M-13 | `security.signature` - PGP-подпись; верифицируется при установке | SC |
| M-14 | `security.unsafe_operations` - все `unsafe`-операции в пакете | SC |

---

## 3. Контрольные суммы (исправление самореференции)

Прежняя редакция включала хеш `package.ymd` внутрь `checksum.sha256`, что создавало самореференцию. Нормативная схема:

| ID | Правило | Ур. |
|---|---|---|
| P-1 | `checksum.sha256` содержит хеши **всех файлов пакета, кроме самого `checksum.sha256`** | SC |
| P-2 | Формат: `<relpath>: <hex64>` по строке на файл; сортировка лексикографическая | SC |
| P-3 | Файлы `.git/`, `*.proof`, `docs/` исключаются из хеширования (настраивается в `main.toml`) | SC |
| P-4 | Итоговая подпись пакета - **PGP detached signature** `checksum.sha256.asc`, а не хеш внутри манифеста | SC |
| P-5 | Реестр хранит отдельный `index.json` с хешем `checksum.sha256` для каждого пакета - это точка доверия, а не сам пакет | SC |

Пример `checksum.sha256`:

```
# SHA256 checksums
# Format: <relpath>: <hex64>
LICENSE: e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
README.md: a1b2c3d4e5f6789012345678901234567890123456789012345678901234abcd
main.toml: 123abc456def789012345678901234567890123456789012345678901234ef01
setup.yad: 456def123abc7890123456789012345678901234567890123456789012345678
src/main.yad: abc123def4567890123456789012345678901234567890123456789012345678
src/core/math.yad: def456abc1237890123456789012345678901234567890123456789012345678
```

---

## 4. Резолвер зависимостей

### 4.1 Алгоритм

| ID | Правило | Ур. |
|---|---|---|
| R-1 | Резолвер ОБЯЗАН быть детерминированным: одинаковый вход → одинаковый `lock.toml` (R-7) | SC |
| R-2 | Разрешение конфликтов - SemVer-совместимое пересечение диапазонов; при пустом пересечении → отказ `R_UNRESOLVABLE` | SC |
| R-3 | При нескольких валидных решениях выбирается лексикографически наименьший кортеж версий (стабильный tie-break) | SC |
| R-4 | Features: объединение (union) всех запрошенных features для одного пакета в графе | SC |
| R-5 | Dev-dependencies НЕ включаются в транзитивное замыкание для конечного артефакта | SC |
| R-6 | Циклические зависимости ЗАПРЕЩЕНЫ → `R_CYCLE` | SC |
| R-7 | Результат резолвера записывается в `lock.toml` (проект) и валидируется при каждой сборке | SC |
| R-8 | Версия `yadro` в `min_yadro`/`max_yadro` проверяется против фактической версии компилятора | SC |

### 4.2 Формат `lock.toml`

```toml
# Автогенерируется. НЕ редактируется вручную.
version = 1
yadro = "0.3.1"

[[package]]
name = "crypto-library"
version = "0.5.2"
source = "registry+https://registry.yadro.dev"
checksum = "sha256:abc123..."
features = ["aes-256"]
dependencies = ["std-async 1.2.0"]
```

---

## 5. Верификация и гранулярность (26.1.5 §10)

Прежняя формулировка «верифицированные пакеты зависят только от верифицированных» нереализуема: `std::os::fs` имеет уровень `check`, и любой пакет с I/O терял статус.

### 5.1 Модель

| ID | Правило | Ур. |
|---|---|---|
| V-1 | Статус верификации - свойство **функции/модуля**, а не пакета целиком (PK-1 из 26.1.5) | SC |
| V-2 | `verified_core` - множество модулей уровня `require`+ | SC |
| V-3 | `trusted_boundary` - множество недоказанных контрактов, на которые опирается `verified_core` | SC |
| V-4 | Вызов функции уровня `check` из `verified_core` допустим, но ОБЯЗАН попасть в `trusted_boundary` и в TCB сертификата (PK-3) | SC |
| V-5 | Пустой `trusted_boundary` при непустом `verified_core` - условие значка Gold и выше (PK-4) | SC |
| V-6 | Сокрытие элемента `trusted_boundary` ЗАПРЕЩЕНО (PK-6) | SC |
| V-7 | `yadro yuppi audit --verification` строит транзитивное замыкание `trusted_boundary` и показывает его | SC |

### 5.2 Пример

```toml
[verification]
level = "require"
prover = "why3"
prover_version = "1.7.1"
verified_core = ["src/core/**", "src/crypto/**"]
trusted_boundary = [
    "std::os::fs::read",
    "std::os::fs::write",
    "std::net::tcp::connect"
]
```

---

## 6. Песочница сборки

### 6.1 Ограничения

| ID | Правило | Ур. |
|---|---|---|
| S-1 | `setup.yad` запускается в изолированной песочнице по умолчанию | SC |
| S-2 | Сеть ЗАПРЕЩЕНА, кроме явно разрешённых endpoints из `main.toml` | SC |
| S-3 | ФС ограничена каталогом пакета и `build/`; доступ к `~/.yadro/cache` - только через API | SC |
| S-4 | Syscall-фильтр: запрещены `ptrace`, `mount`, `reboot`, `setuid` | SC |
| S-5 | Лимиты CPU/RAM задаются в `main.toml` (`[build.limits]`) | SC |
| S-6 | `unsafe`-операции в `setup.yad` требуют `#[justify]` и декларации в `security.unsafe_operations` | SC |
| S-7 | Песочница отключается ТОЛЬКО флагом `--no-sandbox` с явным подтверждением | SC |

### 6.2 Пример

```toml
[build.limits]
cpu_seconds = 300
memory_mb = 2048
network = []                      # пусто = нет сети
network_allow = ["https://crates.io"]   # whitelist
```

---

## 7. Workspace

Workspace - набор связанных пакетов в одном репозитории с общим `lock.toml` и общим кэшем сборок.

### 7.1 Структура

```
my-workspace/
├── workspace.toml                # манифест workspace
├── lock.toml                     # общий lock
├── packages/
│   ├── core/                     # пакет core
│   │   ├── main.toml
│   │   └── src/
│   ├── cli/                      # пакет cli, зависит от core
│   │   ├── main.toml
│   │   └── src/
│   └── tests/                    # dev-пакет
│       ├── main.toml
│       └── src/
└── target/                       # общий кэш сборок
```

### 7.2 `workspace.toml`

```toml
[workspace]
members = ["packages/core", "packages/cli", "packages/tests"]
default-members = ["packages/core", "packages/cli"]
resolver = "2"                    # версия алгоритма резолвера

[workspace.dependencies]          # общие версии
"std-async" = "1.2.0"
"crypto-library" = "0.5.2"

[workspace.verification]
level = "require"
prover = "why3"
```

### 7.3 Правила

| ID | Правило | Ур. |
|---|---|---|
| W-1 | Пакеты workspace МОГУТ ссылаться на другие пакеты workspace через `workspace = true` в `[dependencies]` | SC |
| W-2 | `workspace.dependencies` задаёт единую версию для всех членов; переопределение ЗАПРЕЩЕНО | SC |
| W-3 | `lock.toml` workspace ОБЯЗАН быть единым для всех членов | SC |
| W-4 | Циклические зависимости между членами workspace ЗАПРЕЩЕНЫ → `W_CYCLE` | SC |
| W-5 | `target/` - общий; пересборка члена переиспользует артефакты зависимостей | SC |
| W-6 | `yadro yuppi build` в корне workspace собирает `default-members` | SC |

---

## 8. CLI

### 8.1 Команды

```
# Управление пакетами
yadro yuppi install <spec>              # установить пакет
yadro yuppi install <spec>@<version>    # конкретная версия
yadro yuppi install -g <spec>           # глобально
yadro yuppi uninstall <name>            # удалить
yadro yuppi update <name>               # обновить
yadro yuppi update --all                # все

# Зависимости
yadro yuppi add <spec>                  # добавить в проект
yadro yuppi add -D <spec>               # dev-зависимость
yadro yuppi remove <name>               # удалить из проекта
yadro yuppi list                        # установленные
yadro yuppi tree                        # дерево зависимостей

# Проект
yadro yuppi init                        # инициализация
yadro yuppi build                       # сборка
yadro yuppi test                        # тесты
yadro yuppi publish                     # публикация в реестр
yadro yuppi audit                       # аудит безопасности
yadro yuppi audit --verification        # аудит верификации (V-7)
yadro yuppi audit --capabilities        # аудит capabilities

# Запросы
yadro yuppi search <query>              # поиск
yadro yuppi info <name>                 # информация
yadro yuppi versions <name>             # версии
yadro yuppi outdated                    # устаревшие

# Репозитории
yadro yuppi repo add <name> <url>       # добавить
yadro yuppi repo list                   # список
yadro yuppi repo remove <name>          # удалить
yadro yuppi repo update                 # обновить индексы

# Workspace
yadro yuppi workspace init              # инициализация workspace
yadro yuppi workspace add <path>        # добавить член
yadro yuppi workspace remove <path>     # удалить член
```

### 8.2 Флаги

| Флаг | Значение |
|---|---|
| `--features=<list>` | включить features |
| `--no-default-features` | отключить `features_default` |
| `--target=<triple>` | цель сборки |
| `--verify=none\|check\|require\|certify` | уровень верификации |
| `--no-sandbox` | отключить песочницу (S-7) |
| `--offline` | без сети |
| `--locked` | требовать точного соответствия `lock.toml` |
| `--frozen` | `--locked` + без обновления индексов |
| `--dry-run` | симуляция |
| `--report=human\|json` | формат вывода |

### 8.3 Коды возврата

| Код | Значение |
|---|---|
| `0` | успех |
| `1` | ошибка резолвера (R-2, R-6) |
| `2` | нарушение контракта пакета (M-*) |
| `3` | нарушение песочницы (S-*) |
| `4` | ошибка верификации (V-*) |
| `5` | ошибка сети / реестра (K-*) |
| `6` | нарушение целостности (P-*) |

---

## 9. Реестр

### 9.1 API

| Endpoint | Метод | Назначение |
|---|---|---|
| `/index.json` | GET | индекс реестра |
| `/packages/<name>/index.json` | GET | версии пакета |
| `/packages/<name>/<version>.ymd` | GET | скачивание пакета |
| `/packages/<name>/<version>.toml` | GET | манифест |
| `/search?q=<query>` | GET | поиск |
| `/packages/<name>/<version>/proofs/` | GET | proof-артефакты |
| `/publish` | PUT | публикация (аутентификация) |

### 9.2 Формат `index.json`

```json
{
  "repository": "official",
  "timestamp": "2026-12-02T00:00:00Z",
  "api_version": 1,
  "packages": {
    "crypto-library": {
      "latest": "0.5.2",
      "versions": ["0.5.2", "0.5.1", "0.5.0"],
      "metadata": {
        "0.5.2": {
          "dependencies": {},
          "checksum_sha256": "abc123...",
          "signature_pgp": "-----BEGIN PGP SIGNATURE-----...",
          "size": 1048576,
          "downloads": 1500,
          "verification_level": "require",
          "unsafe_operations": ["ffi"]
        }
      }
    }
  }
}
```

### 9.3 Правила реестра

| ID | Правило | Ур. |
|---|---|---|
| K-1 | Реестр ОБЯЗАН подписывать `index.json` иерархическим ключом | SC |
| K-2 | Certificate pinning для TLS-соединений с реестром | SC |
| K-3 | Публикация требует аутентификации и проверки подписи автора | SC |
| K-4 | Откат версии ЗАПРЕЩЁН; удаление возможно только по решению Architecture Council | SC |
| K-5 | Уязвимости публикуются в `/advisories/`; `yadro yuppi audit` автоматически проверяет | SC |
| K-6 | Метаданные верификации (`verification_level`, `unsafe_operations`) обязательны для публикации | SC |

---

## 10. Кэш

| ID | Правило | Ур. |
|---|---|---|
| C-1 | Исходники кэшируются в `~/.yadro/cache/src/<name>-<version>.ymd` | SC |
| C-2 | Артефакты сборки кэшируются в `target/<triple>/<profile>/` с ключом: хеш исходников + флаги + версия компилятора | SC |
| C-3 | Proof-кэш - в `~/.yadro/cache/proofs/`; ключ - PC-1 из 26.1.5 | SC |
| C-4 | Индексы реестров - в `~/.yadro/cache/registries/<name>/index.json` | SC |
| C-5 | `yadro yuppi clean` очищает кэш; `--proofs` / `--build` / `--all` уточняют область | SC |
| C-6 | Кэш ОБЯЗАН быть воспроизводимым: одинаковый вход → одинаковый ключ (D-3 из 26.1.4) | SC |

---

## 11. Безопасность и supply chain

### 11.1 Цепочка доверия

```
PGP-ключ автора → подпись checksum.sha256.asc
                     ↓
              checksum.sha256 → хеши файлов пакета
                     ↓
              main.toml → зависимости, capabilities, verification
                     ↓
              src/*.yad → исходники
                     ↓
              proofs/*.proof → артефакты верификации
```

### 11.2 Правила

| ID | Правило | Ур. |
|---|---|---|
| Y-1 | Все официальные бинари подписываются ключом YADRO Foundation | SC |
| Y-2 | Воспроизводимые сборки (D-5 из 26.1.4) ОБЯЗАНЫ проверяться `reprotest` | SC |
| Y-3 | Зависимости проверяются по контрольным суммам из `lock.toml` | SC |
| Y-4 | Проприетарные компоненты тулчейнов НЕ вендорятся; объявляются внешними зависимостями | SC |
| Y-5 | `yadro yuppi audit` проверяет: целостность, подписи, уязвимости, capabilities, верификацию | SC |
| Y-6 | Журнал установок с хешами пакетов ОБЯЗАН вестись локально | SC |
| Y-7 | История версий сохраняется для отката | SC |

---

## 12. Конформанс

```
tests/yuppi/manifest/          # M-1…M-14
tests/yuppi/checksum/          # P-1…P-5
tests/yuppi/resolver/          # R-1…R-8, включая негативные (R-2, R-6)
tests/yuppi/workspace/         # W-1…W-6
tests/yuppi/sandbox/           # S-1…S-7
tests/yuppi/verification/      # V-1…V-7
tests/yuppi/registry/          # K-1…K-6
tests/yuppi/cli/               # Y-1…Y-7
tests/yuppi/determinism/       # R-1, C-6
```

Правило без теста не считается нормативным.

---

## Приложение A. Коды диагностик

| Группа | Коды |
|---|---|
| Пакет | `P_INVALID_LAYOUT`, `P_CHECKSUM_MISMATCH`, `P_SIGNATURE_INVALID` |
| Манифест | `M_INVALID_NAME`, `M_INVALID_VERSION`, `M_INVALID_SPDX`, `M_TARGET_UNKNOWN`, `M_FEATURE_CYCLE`, `M_UNSAFE_UNDECLARED` |
| Резолвер | `R_UNRESOLVABLE`, `R_CYCLE`, `R_VERSION_CONFLICT`, `R_YADRO_INCOMPATIBLE` |
| Workspace | `W_CYCLE`, `W_MEMBER_NOT_FOUND`, `W_OVERRIDE_FORBIDDEN` |
| Песочница | `S_NETWORK_DENIED`, `S_FS_DENIED`, `S_SYSCALL_DENIED`, `S_LIMIT_EXCEEDED` |
| Верификация | `V_BOUNDARY_HIDDEN`, `V_LEVEL_MISMATCH`, `V_PROOF_MISSING` |
| Реестр | `K_INDEX_INVALID`, `K_PUBLISH_FORBIDDEN`, `K_ADVISORY_UNCHECKED` |

---

## Приложение B. Миграция с v0.2.0

| Было | Стало |
|---|---|
| `#import std.core.cli` | `use std::core::cli` |
| `checksum.sha256` с хешем `package.ymd` внутри | хеши файлов, подпись отдельно (P-1…P-5) |
| «verified пакеты зависят только от verified» | `verified_core` + `trusted_boundary` (V-1…V-7) |
| `yuppi-core` на YADRO | stage0 на Python, затем self-hosting |
| `setup.yad` без ограничений | песочница по умолчанию (S-1…S-7) |
| Workspace в "Future Extensions" | нормативная секция §7 |
| `--constitution=strict\|balanced\|permissive` | `--verify=none\|check\|require\|certify` |
| `yuppi verify --all-tests` | `yadro yuppi audit --verification` |
| `yuppi install --features ssl,compression` | `yadro yuppi install --features=ssl,compression` |
| `main.toml` с `[security] checksum = "sha256:..."` | `checksum` удалён из манифеста; в `checksum.sha256` |

---

## Приложение C. Вне области действия

| Тема | YUP |
|---|---|
| Ядро языка | 26.1.1 |
| Компилятор и MIR | 26.1.4 |
| Верификация | 26.1.5 |
| GPU | 26.1.7 |
| WASM GC | 26.1.9 |
| `std` | отдельный YUP |

---

## Приложение D. Открытые вопросы

Бинарная дистрибуция предкомпилированных пакетов; плагинная система YUPPI; офлайн-режим с полным функционалом; автоматическое сканирование уязвимостей зависимостей; интеграция с LSP для автодополнения зависимостей; формат обмена сертификатами между реестрами.
