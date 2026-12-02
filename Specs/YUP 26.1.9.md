# YUP 26.1.9 - WebAssembly GC Integration Standard

| Поле | Значение |
|---|---|
| **YUP ID** | 26.1.9 |
| **Title** | WebAssembly GC Integration Standard |
| **Version** | 0.3.1-draft |
| **Status** | Proposed (normative, experimental target) |
| **Author** | CyrOil |
| **Supersedes** | YUP 26.1.9 v0.2.0 (полностью) |
| **Governs** | типы WASM GC, модель памяти с тремя кучами, переходы между кучами, JS FFI, capability-модель, отдельный эмиттер MIR → Wasm |
| **Constitutional Alignment** | YUP 26.1.3, Articles I.1, I.3, II.1, II.2, II.3, III.2, IV.1, IV.2, V.Pillar 1 |
| **Depends on** | 26.1.1 (Core), 26.1.3 (Конституция), 26.1.4 (YadroCMP) |
| **Companion** | 26.1.2 (YUPPI), 26.1.5 (верификация), 26.1.7 (GPU) |

## Abstract

Документ определяет интеграцию WebAssembly GC (heap types proposal) в экосистему YADRO: отдельный эмиттер MIR → Wasm (вне LLVM), систему типов `wasm_gc[T]`/`wasm_struct`/`wasm_array`/`wasm_externref`, модель трёх куч (linear / native GC / WASM GC), правила переходов между кучами, capability-модель JS FFI и ограничения, накладываемые WASI и реентерабельностью JS. Документ **полностью переработан** относительно v0.2.0: удалены нереализуемые механизмы (`try_demote`, LLVM-путь для WASM GC, `gc.barrier`), исправлены все эрраты в примерах, явно закодирована nullability в типах, согласовано с v0.3.1 Core.

---

## 0. Нормативные соглашения

Термины ОБЯЗАН / ЗАПРЕЩЕНО / ДОЛЖЕН ОТКАЗАТЬ и уровни **SC / PT / RPT** наследуются из 26.1.1 §0. Правила этого документа имеют префиксы: `WGC-*` (типы WASM GC), `H-*` (переходы между кучами), `J-*` (JS FFI), `E-*` (эмиттер), `C-*` (capability), `X-*` (конформанс).

---

## 1. Конституционный мандат и реалистичные границы

### 1.1 Что обещает этот документ

| Статья | Механизм |
|---|---|
| I.1 | Статическая проверка границ куч, nullability, capability; трапы только там, где они семантически необходимы |
| I.3 | Адресное пространство и nullability закодированы в типе |
| II.1 | Нет неявных переходов между кучами; цена каждой операции видна в сигнатуре |
| II.2 | `#target wasm=gc` - явная декларация; capability JS - явный whitelist |
| II.3 | `copy_out` - явная цена (аллокация + копирование); `wasm_unique[T]` - явная цена (статическая уникальность) |
| III.2 | Единая модель памяти YADRO расширяется, а не заменяется; переходы - явные операции |
| IV.1 | Детерминированный layout `wasm_struct`; порядок полей = порядок объявления |
| IV.2 | Модулярная проверка capability; GC-ссылки не пересекают WASI-границу |

### 1.2 Явные не-цели (отменены из v0.2.0)

| Было в v0.2.0 | Почему нереализуемо | Стало в v0.3.1 |
|---|---|---|
| WASM GC через LLVM | LLVM wasm32 - только linear memory; `struct.new`/`ref.cast` не генерируются | **Отдельный эмиттер MIR → Wasm** (WasmGcBackend) |
| `try_demote` с `Err(MultipleReferences)` | Tracing GC непрозрачен; счётчик ссылок недоступен | **`copy_out`** (требует `Clone`) или **`wasm_unique[T]`** (статическая уникальность) |
| `gc.barrier` инструкция | Такой инструкции в Wasm GC нет | Удалено; барьеры - свойство аллокатора, не инструкция |
| `may_block` эффект для `wasm32-browser` | Wasm в браузере не блокирует хост | Удалено; блокирующие операции - только через `async` + `Task` |
| `wasm_gc[darray[...]]` | `darray` - линейный тип, не может жить в GC-куче | `wasm_array[wasm_gc[T]]` или `wasm_array[T]` для `Copy`-типов |
| `string` как поле `wasm_struct` | `string` - владеющий линейный тип | Поле - `wasm_array[u8]` с инвариантом UTF-8 |
| Side-channel freedom | Разрушается оптимизатором; требует отдельной модели | Вне области v1 |

---

## 2. Целевая декларация

### 2.1 Расширение `#target`

```
#target
arch = "wasm32"
wasm = "mvp+gc"
wasm_features = ["gc", "reference-types", "bulk-memory"]
```

| Значение `wasm` | Семантика |
|---|---|
| `mvp` | Только linear memory (ядро, 26.1.4 §8.3) |
| `mvp+gc` | Linear memory + WASM GC heap types |
| `mvp+gc+js` | + JS FFI через `wasm_externref` |

### 2.2 Манифест `main.toml`

```toml
[package]
name = "web-ui"
version = "1.0.0"

[build]
targets = ["wasm32-mvp+gc", "wasm32-mvp+gc+js"]

[wasm.gc]
enabled = true
features = ["gc", "reference-types", "bulk-memory"]

[wasm.js_ffi]
capabilities = ["dom", "fetch", "webcrypto"]
```

| ID | Правило | Ур. |
|---|---|---|
| WGC-1 | `wasm = "mvp+gc"` требует `features.gc` в Wasm-флагах цели | SC |
| WGC-2 | JS FFI (`wasm_externref`, `#requires_js`) допустим только при `wasm = "mvp+gc+js"` | SC |
| WGC-3 | `wasm_features` ⊆ {`gc`, `reference-types`, `bulk-memory`, `typed-funcref`} | SC |

---

## 3. Система типов WASM GC

### 3.1 Новые типы

| Тип | Wasm-представление | Nullability | Описание |
|---|---|---|---|
| `wasm_gc[T]` | `(ref $T)` | **non-null** | Ссылка на Wasm GC struct/array |
| `Option[wasm_gc[T]]` | `(ref null $T)` | nullable | Nullable-ссылка |
| `wasm_externref` | `externref` | nullable | Opaque JS-значение |
| `wasm_anyref` | `anyref` | nullable | Универсальный (ограничен) |
| `wasm_struct Name` | `(type $Name (struct ...))` | - | Объявление GC-структуры |
| `wasm_array[T]` | `(type (array (mut $T)))` | - | Однородный GC-массив |

### 3.2 Объявления

```
wasm_struct Person:
    let name: wasm_array[u8]           // UTF-8 строка
    let age: u32
    var parent: Option[wasm_gc[Person]]  // nullable cyclic reference

wasm_array[u32] numbers = wasm_gc::array_alloc[u32](100)
```

| ID | Правило | Ур. |
|---|---|---|
| WGC-4 | Поля `wasm_struct` - либо примитивы, либо `wasm_gc[T]`, либо `wasm_array[T]`, либо `Option[wasm_gc[T]]` | SC |
| WGC-5 | Линейные типы (`darray`, `string`, `gc[T]`, `&T`) ЗАПРЕЩЕНЫ как поля `wasm_struct` → `WGC_LINEAR_FIELD` | SC |
| WGC-6 | Мутабельность полей объявляется через `let`/`var` и отражается в Wasm `(field (mut ...))` | SC |
| WGC-7 | `wasm_array[T]` требует `T` быть примитивом или `wasm_gc[U]` | SC |
| WGC-8 | `wasm_gc[T]` - non-null; присваивание null → `WGC_NULL_ASSIGN` | SC |
| WGC-9 | `wasm_externref` и `wasm_anyref` всегда nullable; извлечение - через `is`-тест или `?` | SC |

### 3.3 Nullability как часть типа

Это ключевое отличие от v0.2.0. В Wasm GC `(ref $T)` и `(ref null $T)` - **разные типы**, и `ref.as_non_null` трапится при null. Чтобы скрытые трапы не нарушали Article I.2:

| ID | Правило | Ур. |
|---|---|---|
| WGC-10 | `wasm_gc[T]` всегда non-null; компилятор гарантирует, что значение не null на всех путях | SC |
| WGC-11 | Nullable-ссылка - **только** через `Option[wasm_gc[T]]`; `ref.as_non_null` генерируется только после `is Some`-теста | SC |
| WGC-12 | Попытка передать `Option[wasm_gc[T]]` в слот `wasm_gc[T]` без проверки → `WGC_NULLABILITY_MISMATCH` | SC |
| WGC-13 | `ref.as_non_null` без предшествующего теста ЗАПРЕЩЁН; используется только внутри lowered `is Some` | SC |

### 3.4 Отношение к родным типам YADRO

| YADRO-тип | Можно ли в `wasm_struct`? | Альтернатива |
|---|---|---|
| `i8..i128`, `u8..u128`, `f32`, `f64`, `bool` | ✅ | - |
| `char` | ✅ | как `i32` |
| `string` | ❌ | `wasm_array[u8]` + инвариант UTF-8 |
| `darray[T]` | ❌ | `wasm_array[T]` (для `Copy`) или `wasm_array[wasm_gc[T]]` |
| `gc[T]` | ❌ | `wasm_gc[T]` (другая куча) |
| `&T`, `&mut T` | ❌ | `wasm_gc[T]` + `&mut` через метод |
| `dict`, `set` | ❌ | Реализация поверх `wasm_array` + `wasm_struct` |

---

## 4. Модель памяти: три кучи

```
┌───────────────────────────────────────────────────────────┐
│                    YADRO Runtime                          │
├───────────────────┬───────────────────┬───────────────────┤
│ Linear Memory     │ Native GC Heap    │ WASM GC Heap      │
│ (Article V.P1)    │ (gc[T], gsync)    │ (wasm_gc[T])      │
├───────────────────┼───────────────────┼───────────────────┤
│ • Unique owner    │ • Ref-counted     │ • Tracing GC      │
│ • &T / &mut T     │ • Manual cycles   │ • Cycles OK       │
│ • Zero-cost       │ • Moderate cost   │ • Runtime cost    │
│ • Deterministic   │ • Deterministic   │ • Non-det.        │
└───────────────────┴───────────────────┴───────────────────┘
         │                    │                   │
         └──────────┬─────────┴──────────┬────────┘
                    │                    │
           Explicit conversion   Explicit conversion
           (zero-cost where safe) (cost apparent in type)
```

### 4.1 Переходы Linear → WASM GC

| Операция | Семантика | Требование | Эффект |
|---|---|---|---|
| `wasm_gc::promote(value)` | Move в WASM GC; linear-источник мёртв | `value` - владеющий | `alloc` |
| `wasm_gc::copy(value)` | Копирование в WASM GC; linear-источник жив | `value: Copy` | `alloc` |
| `wasm_gc::clone_into(value)` | Копирование через `Clone` | `value: Clone` | `alloc` |

```
let person: Person = Person.new("Alice", 30)
let gc_person: wasm_gc[Person] = wasm_gc::promote(person)
// person мёртв после promote

let data: u32 = 42
let gc_data: wasm_gc[u32] = wasm_gc::copy(data)
// data жив (Copy)
```

| ID | Правило | Ур. |
|---|---|---|
| H-1 | `promote` - move; источник мёртв статически (O-2) | SC |
| H-2 | `promote` запрещён для типов с деструктором, не совместимым с WASM GC → `H_PROMOTE_DROP` | SC |
| H-3 | `copy` требует `Copy`; `clone_into` требует `Clone` | SC |
| H-4 | Все три операции несут эффект `alloc` (F-1) | SC |
| H-5 | Заимствования (`&T`) НЕ могут быть promoted; только владеющие значения | SC |

### 4.2 Переходы WASM GC → Linear

В v0.2.0 предлагался `try_demote`, возвращающий `Err(MultipleReferences)` при наличии других ссылок. Это **нереализуемо**: tracing GC не предоставляет счётчик ссылок.

**Нормативное решение:**

| Операция | Семантика | Требование | Эффект |
|---|---|---|---|
| `copy_out(gc_val)` | Копирование в linear; GC-объект жив | `T: Clone` | `alloc` |
| `move_out(unique_val)` | Move из `wasm_unique[T]`; GC-объект мёртв | `unique_val: wasm_unique[T]` | - |

```
let gc_person: wasm_gc[Person] = ...
let person: Person = copy_out(gc_person)?   // требует Person: Clone
// gc_person жив

let unique: wasm_unique[Person] = wasm_gc::unique(person)
let back: Person = move_out(unique)
// unique мёртв
```

| ID | Правило | Ур. |
|---|---|---|
| H-6 | `try_demote` **удалён**; использование → `H_TRY_DEMOTE_REMOVED` | SC |
| H-7 | `copy_out` требует `Clone`; цена - аллокация + копирование - видна в сигнатуре (`effects[alloc]`) | SC |
| H-8 | `wasm_unique[T]` - линейный тип; move из него уникален и статически проверяем | SC |
| H-9 | `wasm_unique[T]` создаётся только из свежеаллоцированного `wasm_gc[T]`, на который нет других ссылок (доказуемо компилятором) | SC |
| H-10 | Попытка создать `wasm_unique` из разделяемой ссылки → `H_NOT_UNIQUE` | SC |

### 4.3 Уникальность через `wasm_unique[T]`

`wasm_unique[T]` - это **статический маркер**, а не runtime-свойство. Компилятор отслеживает:

1. `wasm_gc::alloc_unique(value)` создаёт `wasm_unique[T]`, если `value` - свежее значение, не逃逸ющее.
2. `wasm_unique[T]` ведёт себя как линейный тип: move, нельзя копировать, нельзя иметь два `&mut`.
3. `move_out(unique)` разрушает GC-объект и возвращает linear-значение.

```
fun process() -> Person:
    let u: wasm_unique[Person] = wasm_gc::alloc_unique(Person.new("Bob", 25))
    // u - единственный владелец GC-объекта
    mutate(u)
    return move_out(u)   // GC-объект разрушен, Person возвращён
```

| ID | Правило | Ур. |
|---|---|---|
| H-11 | `wasm_unique[T]` - линейный тип (O-1); `Copy`/`Clone` запрещены | SC |
| H-12 | `alloc_unique` требует, чтобы аргумент не был заимствован | SC |
| H-13 | `move_out` - единственный способ получить linear-значение из `wasm_unique` | SC |

---

## 5. JS FFI и capability-модель

### 5.1 Capability-декларация

```
#cap
capabilities = ["dom", "fetch"]
```

| ID | Правило | Ур. |
|---|---|---|
| C-1 | JS FFI допустим только при `wasm = "mvp+gc+js"` (WGC-2) | SC |
| C-2 | Каждая JS-функция ОБЯЗАНА нести `extern "js"` и декларировать требуемые capability | SC |
| C-3 | Capability проверяется статически по whitelist в `main.toml`; несоответствие → `C_MISSING_CAPABILITY` | SC |
| C-4 | Рантайм-токены capability ЗАПРЕЩЕНЫ (II.3); проверка полностью статическая | SC |

### 5.2 Объявление JS-функций

```
extern "js" fun get_element_by_id(id: string) -> Option[wasm_externref]
    effects[io::dom]

extern "js" fun set_text(element: wasm_externref, text: string)
    effects[io::dom]

extern "js" fun fetch_url(url: string) -> Task[wasm_externref]
    effects[io::net, suspend]
```

| ID | Правило | Ур. |
|---|---|---|
| J-1 | Возврат `wasm_externref` из JS - всегда `Option`, т.к. JS может вернуть `null`/`undefined` | SC |
| J-2 | JS-функции несут эффект `io::dom` / `io::net` / `io::ipc` (уточнения `io`) | SC |
| J-3 | Блокирующие JS-операции возвращают `Task[T]` с эффектом `suspend`; синхронный `may_block` ЗАПРЕЩЁН | SC |

### 5.3 Callback'и и реентерабельность

JS может вызвать callback в любой момент, в том числе когда живо `&mut` на линейное состояние. Это нарушило бы O-4 (один `&mut`).

| ID | Правило | Ур. |
|---|---|---|
| J-4 | Callback, передаваемый в JS, ЗАПРЕЩЁН захватывать `&mut` на linear-состояние → `J_CALLBACK_MUT_BORROW` | SC |
| J-5 | Callback может захватывать только: `wasm_gc[T]`, `wasm_externref`, `Copy`-значения, индексы/хендлы | SC |
| J-6 | Callback-обёртка - `wasm_externref`; её время жизни управляется JS, но YADRO-часть - через `Drop` | SC |

```
// ПРАВИЛЬНО: callback захватывает только wasm_gc
fun setup_handler(element: wasm_externref, state: wasm_gc[AppState]):
    let cb: wasm_externref = js_callback::wrap(
        move fun():
            state.update()   // state - wasm_gc, не &mut
    )
    add_event_listener(element, "click", cb)

// НЕПРАВИЛЬНО: callback захватывает &mut
fun bad_handler(element: wasm_externref, state: &mut AppState):
    let cb = js_callback::wrap(move fun():
        state.update()   // ОШИБКА: &mut не может быть захвачен
    )
```

### 5.4 WASI-граница

GC-ссылки (`wasm_gc[T]`, `wasm_externref`) **не могут** пересекать границу WASI / component model - canonical ABI работает только через linear memory.

| ID | Правило | Ур. |
|---|---|---|
| J-7 | Экспорт функции с аргументом/возвратом `wasm_gc[T]` / `wasm_externref` ЗАПРЕЩЁН для WASI → `J_WASI_GC_BOUNDARY` | SC |
| J-8 | Экспорт допустим только для `wasm32-browser+js`, где хост - JS-окружение | SC |
| J-9 | Для WASI-экспорта необходимо `copy_out` / `copy` перед передачей через linear memory | SC |

---

## 6. Интеграция с YadroCMP (отдельный эмиттер)

### 6.1 Архитектура

```
MIR ──► (если цель wasm32-mvp+gc) ──► WasmGcBackend
                                           │
                                           ├── Wasm Type Builder
                                           │    (struct/array declarations)
                                           │
                                           ├── Wasm Instruction Emitter
                                           │    (struct.new, ref.cast, etc.)
                                           │
                                           └── Wasm Module Writer
                                                │
                                                ├── .wat (text)
                                                └── .wasm (binary)
```

**LLVM не участвует в этом пути.** Это не «бэкенд в рамках LLVM», а **полностью отдельный эмиттер**, аналогичный `TextIRBackend` для CPU.

| ID | Правило | Ур. |
|---|---|---|
| E-1 | `WasmGcBackend` реализует интерфейс `Backend` (26.1.4 §8.1) | SC |
| E-2 | Эмиттер работает напрямую с MIR, минуя LLVM IR | SC |
| E-3 | Эмиттер ОБЯЗАН проходить тот же конформанс-suite, что и CPU-бэкенды | SC |
| E-4 | Эмиттер поддерживает только `wasm32-mvp+gc` и `wasm32-mvp+gc+js`; для `mvp` используется LLVM | SC |

### 6.2 Capability-матрица

| Конструкция | `mvp` | `mvp+gc` | `mvp+gc+js` |
|---|---|---|---|
| Linear memory, арифметика | ✅ | ✅ | ✅ |
| `gc[T]`, `gsync[T]` | ✅ | ✅ | ✅ |
| `wasm_gc[T]`, `wasm_struct`, `wasm_array` | ❌ | ✅ | ✅ |
| `wasm_externref` | ❌ | ❌ | ✅ |
| JS FFI, callback'и | ❌ | ❌ | ✅ |
| WASI-экспорт | ✅ | ✅ | ✅ (но без GC-типов) |

Попытка использовать недоступную конструкцию → `E_TARGET_UNSUPPORTED`.

### 6.3 Lowering MIR → Wasm

| MIR | Wasm инструкция |
|---|---|
| `RcAlloc(T)` для `wasm_gc[T]` | `struct.new $T` |
| `RcInc(place)` | нет инструкции (tracing GC) |
| `RcDec(place)` | `ref.null` + `drop` (или просто `drop`) |
| `Ref(region, mut, place)` для `wasm_gc` | `ref.as_non_null` (после null-check) |
| `Discriminant(place)` для enum в GC | `struct.get $T $tag` |
| `SwitchInt` по GC-тегу | `br_table` |
| `Call` JS-функции | `call $js_import` |
| `copy_out(place)` | рекурсивный обход + `struct.new` в linear memory |
| `move_out(unique)` | `struct.get` по всем полям + `drop` GC-ссылки |

---

## 7. Пример: Constitutionally Verified WASM Application

```
use std::core::cli
use std::collections::darray
use std::wasm_gc::heap
use std::wasm_gc::dom

#cap
capabilities = ["dom"]

#target
arch = "wasm32"
wasm = "mvp+gc+js"
wasm_features = ["gc", "reference-types", "bulk-memory"]

// Linear memory data structure (deterministic)
struct TodoItem:
    let id: u64
    let title: string
    let completed: bool

// WASM GC heap representation for JS interop
wasm_struct JsTodoItem:
    let title: wasm_array[u8]              // UTF-8
    let completed: bool
    var parent: Option[wasm_gc[JsTodoItem]]  // nullable cyclic ref

// Convert linear → GC representation (explicit cost)
fun todo_to_js(item: TodoItem) -> wasm_gc[JsTodoItem] effects[alloc]:
    let title_arr: wasm_array[u8] = wasm_gc::string_to_array(item.title)
    return wasm_gc::alloc(JsTodoItem{
        title: title_arr,
        completed: item.completed,
        parent: None
    })

// Main application entry point
fun wasm_entry_point() -> wasm_gc[App] effects[alloc]:
    // Initialize linear memory state
    let todos: darray[TodoItem] = [
        TodoItem{1, "Learn YADRO", false},
        TodoItem{2, "Build WASM app", true}
    ]

    // Explicit promotion to WASM GC heap for JS interop
    let js_todos: wasm_array[wasm_gc[JsTodoItem]] =
        wasm_gc::array_alloc[wasm_gc[JsTodoItem]](todos.len())
    var idx: u32 = 0
    for item in todos:
        js_todos[idx] = todo_to_js(item)
        idx += 1

    // Render to DOM with explicit capability check
    let root: wasm_externref = dom::get_element_by_id("app")?
    render_todos(root, js_todos)

    // Return GC-rooted application object
    return wasm_gc::alloc(App{ todos: js_todos })
```

**Конституционные гарантии:**
- Все переходы между кучами явные (H-1…H-5).
- JS capabilities объявлены upfront (C-1…C-3).
- Nullability закодирована в типах: `Option[wasm_gc[JsTodoItem]]` - nullable, `wasm_gc[JsTodoItem]` - non-null (WGC-8…WGC-13).
- Linear memory остаётся дефолтом для core-логики (Pillar 1).
- Callback'и не захватывают `&mut` (J-4, J-5).

---

## 8. Безопасность и границы

### 8.1 Тиры безопасности

| Tier | Аннотация | Гарантии | Конституционная основа |
|---|---|---|---|
| Linear-only | (default) | Pure linear memory, no GC | Pillar 1 |
| WASM GC | `#target wasm=mvp+gc` | Explicit GC heap, safety checks | II.1 |
| JS FFI | `#target wasm=mvp+gc+js` | Capability-limited JS interop | II.2 |
| Unsafe WASM | `unsafe` + `#[justify]` | Raw Wasm instructions | III.3 |

### 8.2 Недетерминизм GC

WASM GC вводит недетерминированное время сбора мусора. Это признаётся явно:

```
// Функция с недетерминированным поведением ОБЯЗАНА декларировать эффект
fun measure_allocation_time() -> u64 effects[nondet::gc, nondet::time]:
    let start: u64 = time::now()
    let obj: wasm_gc[HeavyObject] = wasm_gc::alloc(HeavyObject.new())
    return time::now() - start   // GC может сработать здесь

// Детерминированная альтернатива через арену
fun measure_allocation_time_deterministic() -> u64 effects[alloc]:
    arena a:
        let obj: &'a HeavyObject = a.alloc(HeavyObject.new())
        let start: u64 = time::now()
        // ... работа с obj ...
        return time::now() - start
```

| ID | Правило | Ур. |
|---|---|---|
| WGC-14 | Функции, аллоцирующие в WASM GC, ОБЯЗАНЫ нести эффект `nondet::gc` (если аллокация может триггерить collection) | SC |
| WGC-15 | `#[critical]` запрещает `nondet::gc` (F-7); такие функции используют арены или linear memory | SC |

---

## 9. YUPPI-интеграция

### 9.1 Манифест

```toml
[package]
name = "web-components"
version = "1.2.0"

[wasm.targets]
wasm32-mvp+gc = { features = ["gc"] }
wasm32-mvp+gc+js = { features = ["gc", "reference-types"], capabilities = ["dom", "fetch"] }

[wasm.exports]
main = "src/main.yad::wasm_entry_point"
js_glue = "glue.js"

[wasm.imports]
js = [
  { name = "env", module = "dom", capabilities = ["dom"] },
  { name = "net", module = "fetch", capabilities = ["fetch"] }
]
```

### 9.2 Дистрибуция

```
web-package.ymd/
├── main.toml
├── src/
│   └── components.yad
├── wasm_bin/
│   ├── wasm32-mvp+gc/
│   │   └── main.wasm
│   └── wasm32-mvp+gc+js/
│       ├── main.wasm
│       ├── main.js          # JS glue code
│       └── package.json
├── checksum.sha256
└── SECURITY.md              # Capability audit report
```

---

## 10. Конформанс

```
tests/wasm_gc/types/              # WGC-1…WGC-13
tests/wasm_gc/transitions/        # H-1…H-13
tests/wasm_gc/js_ffi/             # J-1…J-9
tests/wasm_gc/capability/         # C-1…C-4
tests/wasm_gc/emitter/            # E-1…E-4
tests/wasm_gc/examples/           # полные приложения
tests/wasm_gc/negative/           # негативные кейсы: null, linear в GC, callback &mut
```

**Обязательные негативные тесты:**
- `wasm_gc[T] = null` → `WGC_NULL_ASSIGN`
- `darray[T]` как поле `wasm_struct` → `WGC_LINEAR_FIELD`
- `try_demote` → `H_TRY_DEMOTE_REMOVED`
- `&mut` в callback → `J_CALLBACK_MUT_BORROW`
- Экспорт `wasm_gc[T]` через WASI → `J_WASI_GC_BOUNDARY`
- JS FFI без `wasm=mvp+gc+js` → `WGC-2`

---

## Приложение A. Коды диагностик

| Группа | Коды |
|---|---|
| Типы WASM GC | `WGC_LINEAR_FIELD`, `WGC_NULL_ASSIGN`, `WGC_NULLABILITY_MISMATCH`, `WGC_ARRAY_ELEMENT`, `WGC_FEATURE_MISSING` |
| Переходы | `H_PROMOTE_DROP`, `H_TRY_DEMOTE_REMOVED`, `H_NOT_UNIQUE`, `H_BORROW_PROMOTE`, `H_COPY_NO_CLONE` |
| JS FFI | `J_CALLBACK_MUT_BORROW`, `J_WASI_GC_BOUNDARY`, `J_NULL_RETURN`, `J_BLOCKING_SYNC` |
| Capability | `C_MISSING_CAPABILITY`, `C_UNDECLARED_JS` |
| Эмиттер | `E_TARGET_UNSUPPORTED`, `E_WASM_INVALID`, `E_FEATURE_MISMATCH` |

---

## Приложение B. Миграция с v0.2.0

| Было | Стало |
|---|---|
| `wasm = "gc-2.0"` | `wasm = "mvp+gc"` / `mvp+gc+js` |
| `typed-gc` feature | удалено (не существует в Wasm spec) |
| WASM GC через LLVM | отдельный `WasmGcBackend` |
| `try_demote` → `Err(MultipleReferences)` | `copy_out` (требует `Clone`) или `wasm_unique[T]` |
| `gc.barrier` инструкция | удалена |
| `wasm_gc[darray[T]]` | `wasm_array[T]` или `wasm_array[wasm_gc[T]]` |
| `string` как поле `wasm_struct` | `wasm_array[u8]` |
| `may_block` эффект для browser | удалён; только `Task` + `suspend` |
| `JsTodo` vs `JsTodoItem` | унифицировано |
| `dom::get_element_by_id` → `DomElement` | → `Option[wasm_externref]` |
| `wasm_anyref` как «универсальный» | с ограничениями; не кастуется к struct без `ref.cast` |
| `#[unsafe(wasm_gc)]` | `unsafe` + `#[justify("…")]` |
| `#[effect(js_event)]` | `effects[io::dom]` |
| `#requires_js` | `#cap` + `main.toml` |
| Runtime capability tokens | статическая проверка по whitelist |

---

## Приложение C. Открытые вопросы

- Теория float (IEEE) в WASM GC (согласование с 26.1.5).
- Инкрементальный proof-кэш для WASM GC-модулей.
- Оптимизация `copy_out` для больших структур (lazy copying).
- Интеграция с component model (когда стабилизируется).
- Интероперабельность с другими GC-языками в одном Wasm-модуле.

---

*Конец документа YUP 26.1.9 v0.3.1-draft.*

---

## Что закрыто этим документом

| Блокер из аудита | Статус |
|---|---|
| **Y-23** LLVM не имеет бэкенда WASM GC | ✅ §6: отдельный `WasmGcBackend` |
| **Y-24** `try_demote` невозможен | ✅ §4.2: `copy_out` + `wasm_unique[T]` |
| **Y-25** Nullability не закодирована | ✅ §3.3: `wasm_gc[T]` non-null, `Option[wasm_gc[T]]` nullable |
| **Y-26** GC-ссылки не пересекают WASI | ✅ §5.4: J-7…J-9 |
| **Y-27** Реентерабельность JS | ✅ §5.3: J-4…J-6 |
| **Y-28** Эрраты в примерах | ✅ §7: исправлены все |
| **Y-29** Арена возвращает `gc<T>` | ✅ D2 из 26.1.1 (единая модель регионов) |
| **Y-30** Шесть синтаксисов эффектов | ✅ D5 из 26.1.1: единая клауза `effects[...]` |
| **Y-32** Why3 не подходит для GPU/GC | ✅ §10: отдельный конформанс-suite |
