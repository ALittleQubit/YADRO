# YUP 26.1.4 - YadroCMP: Compiler Implementation Standard

| Поле | Значение |
|---|---|
| **YUP ID** | 26.1.4 |
| **Title** | YadroCMP: Compiler Implementation Standard |
| **Version** | 0.3.1-draft |
| **Status** | Proposed (normative) |
| **Author** | CyrOil |
| **Supersedes** | YUP 26.1.4 v0.2.0; 26.1.4 v0.3.0-draft |
| **Governs** | пайплайн, MIR, lowering, оптимизационный контракт, бэкенды, рантайм, драйвер |
| **Constitutional Alignment** | YUP 26.1.3, Articles I-VI |
| **Depends on** | 26.1.1 (Core), 26.1.3 (Конституция) |
| **Companion** | 26.1.2 (YUPPI), 26.1.5 (верификация), 26.1.7 / 26.1.9 (experimental targets) |

## Abstract

Документ определяет эталонную реализацию компилятора YADRO: стадии пайплайна и их инварианты, промежуточное представление MIR, нормативные таблицы lowering в MIR и далее в LLVM IR, оптимизационный контракт, верификационную развилку, интерфейс бэкендов, минимальный рантайм и требования к дистрибуции. Документ заменяет прежнюю формулировку «конституционной проверки после генерации LLVM IR» на реализуемую схему.

---

## 0. Нормативные соглашения

Термины ОБЯЗАН / ЗАПРЕЩЕНО / ДОЛЖЕН ОТКАЗАТЬ и уровни **SC / PT / RPT** наследуются из 26.1.1 §0. Правила этого документа имеют префиксы: `M-*` (MIR), `P-*` (пост-проверки), `B-*` (бэкенды), `D-*` (детерминизм), `C-*` (конформанс).

---

## 1. Конституционный мандат: корректная реализация

Article VI.4 делает компилятор стражем Конституции. Прежняя редакция требовала проверять «отсутствие скрытого control flow» **после** оптимизаций LLVM - это нереализуемо: инлайнинг, размотка циклов и векторизация по определению меняют CFG. Нормативная схема:

| Принцип | Где проверяется | Что именно |
|---|---|---|
| I.1, I.3 | HIR + MIR | типы, владение, регионы, инициализация, исчерпывающность |
| II.1 | HIR + MIR | отсутствие неявных преобразований, drop-флагов, скрытого диспатча |
| II.3 | HIR | эффекты `alloc`/`io`, явный `dyn`, `unsafe`-обоснования |
| III.1 | MIR + LLVM | мономорфизация, статический апкаст, инлайнинг абстракций |
| IV.1 | MIR + LLVM | детерминированный layout, запрет fast-math, воспроизводимость |
| IV.2 | HIR + VIR | наследование контрактов, замыкание эффектов |
| IV.3 | HIR + MIR + LLVM | набор эффектов сохраняется как метаданные функции |

**Нормативно:** конституционные проверки выполняются на **HIR и MIR**. На LLVM IR выполняются только узкие, реализуемые пост-проверки (§6.3). Обещание «битовой идентичности между уровнями оптимизации» ЗАМЕНЯЕТСЯ на «идентичность наблюдаемого поведения абстрактной машины YADRO», проверяемую дифференциальными тестами (§13).

---

## 2. Архитектура пайплайна

```
.yad
  ↓ Lexer            (26.1.1 §3: INDENT/DEDENT)
Tokens
  ↓ Parser           (26.1.1 §5)
AST
  ↓ Name resolution, type inference, region/borrow check, effect closure
HIR (typed, regions, effects)          ← SC-правила T/O/R/S/F/H
  ↓ Monomorphization (типы и effect-переменные)
Mono-HIR
  ↓ MIR build + drop elaboration
MIR                                   ← M-инварианты, верификатор
  ├──────────────► VIR ──► пруверы (26.1.5)   [PT-обязательства]
  ↓ Spec/ghost erasure
MIR (codegen-ready)
  ↓ Backend
LLVM IR ──► constrained passes ──► пост-проверки P-* ──► obj / asm
  │
  └─ (TextIRBackend: .ll → внешние opt/llc)
  ↓ Link (+ libyadro_rt, #link)
Артефакт
```

**Инварианты стадий.** AST - только синтаксис, без имён. HIR - все имена разрешены, все типы и регионы известны, эффекты замкнуты. Mono-HIR - обобщений нет. MIR - управление явно, владение и разрушение явно, обобщений и `spec` нет после стирания. LLVM IR - SSA, целевая модель данных установлена.

---

## 3. MIR: спецификация

### 3.1 Свойства

MIR ОБЯЗАН быть: целе-независимым, мономорфным, с явным CFG, с явными операциями владения и разрушения, с явными проверками безопасности, сериализуемым в текст и детерминированным при печати. MIR **не** SSA - это CFG над локальными местами; SSA строится бэкендом.

### 3.2 Структура

```ebnf
mir_module   = { mir_global } { mir_fn } { mir_vtable } ;
mir_fn       = "fn" ident signature "{" locals { basic_block } "}" ;
signature    = "(" [ local_decl { "," local_decl } ] ")" "->" type effects_clause ;
locals       = "locals" "{" { local_decl } "}" ;
local_decl   = place ":" type [ "=" "arg" ident ] [ storage_attr ] ;
storage_attr = "ghost" | "temp" ;
basic_block  = label ":" { statement } terminator ;
label        = "bb" digit { digit } ;
statement    = assign | storage_live | storage_dead | drop | region_op | annotation ;
assign       = place "=" rvalue ;
storage_live = "StorageLive" "(" place ")" ;
storage_dead = "StorageDead" "(" place ")" ;
drop         = "Drop" "(" place ")" ;
region_op    = ( "RegionBegin" | "RegionEnd" ) "(" lifetime ")" ;
annotation   = "Annot" "(" ident "," str_lit ")" ;
mir_global   = "global" ident ":" type "=" const_value ;
mir_vtable   = "vtable" ident "for" type "=" "{" [ ident { "," ident } ] "}" ;

place        = local | projection ;
local        = "_" digit { digit } ;
projection   = place "." ident
             | place "[" operand "]"
             | "*" place
             | place ".downcast" "[" ident "]" ;

operand      = "Copy" "(" place ")" | "Move" "(" place ")" | "Const" "(" const_value ")" ;
const_value  = int_lit | float_lit | str_lit | bool_lit | unit_lit ;

rvalue       = "Use" "(" operand ")"
             | "BinOp" "(" binop "," operand "," operand ")"
             | "UnOp" "(" unop "," operand ")"
             | "Cast" "(" cast_kind "," operand ")"
             | "Ref" "(" lifetime "," mutability "," place ")"
             | "AddrOf" "(" place ")"
             | "Len" "(" place ")"
             | "Aggregate" "(" agg_kind "," [ operand { "," operand } ] ")"
             | "Discriminant" "(" place ")"
             | "Call" "(" callee "," [ operand { "," operand } ] "," effects_clause ")"
             | "IndirectCall" "(" operand "," [ operand { "," operand } ] "," effects_clause ")"
             | "RcAlloc" "(" operand ")"
             | "RcInc" "(" place ")"
             | "RcDec" "(" place ")"
             | "RcUpgrade" "(" place ")"
             | "ArenaAlloc" "(" lifetime "," operand ")"
             | "InlineAsm" "(" str_lit "," [ asm_operand { "," asm_operand } ] ")"
             | "Format" "(" [ operand { "," operand } ] ")" ;

binop        = "Add" | "Sub" | "Mul" | "Div" | "Mod" | "DivFloor" | "ModFloor"
             | "Pow" | "And" | "Or" | "Xor" | "Shl" | "Shr" | "Eq" | "Ne"
             | "Lt" | "Le" | "Gt" | "Ge" ;
unop         = "Neg" | "Not" | "BitNot" ;
cast_kind    = "IntToInt" | "FloatToFloat" | "IntToFloat" | "FloatToInt"
             | "PtrToPtr" | "Unsize" ;
agg_kind     = "Tuple" | "Array" | "Struct" ident | "Enum" ident ident ;
mutability   = "mut" | "immut" ;
callee       = ident ;
asm_operand  = ( "output" | "input" ) "(" str_lit ")" operand ;

terminator   = "Goto" "(" label ")"
             | "SwitchInt" "(" operand ")" "->" "[" switch_arm { "," switch_arm } [ "," "otherwise" ":" label ] "]"
             | "Assert" "(" operand "," trap_code ")" "->" "[" "ok" ":" label "," "fail" ":" label "]"
             | "Return"
             | "Abort" "(" trap_code ")"
             | "Suspend" "(" operand "," label ")"
             | "Unreachable" ;
switch_arm    = const_value ":" label ;
trap_code    = ident ;
```

`Drop` - **только statement**. Терминатор `Drop(place, target)` удалён: unwind отсутствует (L-7), целевой блок не нужен.

### 3.3 Места, операнды, rvalue

| Категория | Формы |
|---|---|
| **Place** | `_n`, `place.field`, `place[index]`, `*place`, `place.downcast[Variant]` |
| **Operand** | `Copy(place)` (только `Copy`-типы), `Move(place)`, `Const(literal)` |
| **Rvalue** | `Use(op)`, `BinOp(op, a, b)`, `UnOp(op, a)`, `Cast(kind, op)`, `Ref(region, mut, place)`, `AddrOf(place)`, `Len(place)`, `Aggregate(kind, ops)`, `Discriminant(place)`, `Call(fn, args, effects)`, `IndirectCall(ptr, args, effects)`, `RcAlloc(op)`, `RcInc(place)`, `RcDec(place)`, `RcUpgrade(place)`, `ArenaAlloc(region, op)`, `InlineAsm(...)`, `Format(args)` |

`Move(place)` помечает источник мёртвым **статически**; runtime drop-флагов нет (O-3).

### 3.4 Терминаторы

| Терминатор | Семантика |
|---|---|
| `Goto(bb)` | безусловный переход |
| `SwitchInt(op) -> [val: bb, …, otherwise: bb]` | ветвление по целому/тегу |
| `Assert(cond, code) -> [ok: bb, fail: bb]` | проверка обязательства (S-1…S-5) |
| `Return` | возврат значения из `_0` |
| `Abort(code)` | аварийное завершение, `noreturn` |
| `Suspend(state, resume_bb)` | приостановка async-задачи |
| `Unreachable` | недостижимо; появляется только после `Abort` |

### 3.5 Типы, регионы, эффекты

Каждое место несёт тип и регион. Каждый `Call`/`IndirectCall` несёт **разрешённый** набор эффектов. Функция несёт объявленный набор и аннотации `spec` до стирания. `RegionBegin('a)` / `RegionEnd('a)` ограничивают арену.

### 3.6 Инварианты MIR

| ID | Инвариант | Ур. |
|---|---|---|
| M-1 | Каждый блок заканчивается ровно одним терминатором | SC |
| M-2 | Все цели переходов существуют; недостижимых блоков нет после DCE | SC |
| M-3 | Каждое место имеет объявленный тип; проекции типокорректны | SC |
| M-4 | Чтение места допустимо только после записи на всех путях | SC |
| M-5 | `Move` из мёртвого места ЗАПРЕЩЁН | SC |
| M-6 | `Copy` допустим только для `Copy`-типов | SC |
| M-7 | Одновременно не более одного `&mut` либо N `&` на место | SC |
| M-8 | Регион ссылки не переживает регион владельца | SC |
| M-9 | `ArenaAlloc` только внутри `RegionBegin/End` того же региона | SC |
| M-10 | Эффекты вызова ⊆ эффектов функции | SC |
| M-11 | `Drop` вызывается ровно один раз на владеющее место, в обратном порядке объявления | SC |
| M-12 | Обобщений, `spec`-блоков и ghost-мест нет после стирания | SC |
| M-13 | `Assert` присутствует для каждого неснятого обязательства | SC |
| M-14 | `Unreachable` только непосредственно после `Abort` | SC |
| M-15 | Печать MIR детерминирована (порядок мест, блоков, символов) | SC |

Верификатор MIR ОБЯЗАН запускаться после каждого MIR-прохода в отладочной сборке и по флагу `--verify-mir`.

### 3.7 Пример

YADRO:

```
pub fun abs_diff(a: u32, b: u32) -> u32:
    if a > b:
        return a - b
    else:
        return b - a
```

MIR до оптимизации:

```
fn abs_diff(_1: u32, _2: u32) -> u32 effects[] {
  locals { _0: u32  _1: u32 = arg a  _2: u32 = arg b  _3: bool }
  bb0: _3 = BinOp(Gt, Copy(_1), Copy(_2))
       SwitchInt(Copy(_3)) -> [1: bb1, otherwise: bb2]
  bb1: Assert(BinOp(Ge, Copy(_1), Copy(_2)), S_UNDERFLOW) -> [ok: bb3, fail: bb9]
  bb3: _0 = BinOp(Sub, Copy(_1), Copy(_2))
       Return
  bb2: Assert(BinOp(Ge, Copy(_2), Copy(_1)), S_UNDERFLOW) -> [ok: bb4, fail: bb9]
  bb4: _0 = BinOp(Sub, Copy(_2), Copy(_1))
       Return
  bb9: Abort(S_UNDERFLOW)
}
```

Проход снятия обязательств по доминирующим условиям удаляет оба `Assert` (условие ветвления влечёт предусловие) - это и есть механизм **prove-or-trap** в терминах IR. После удаления `bb9` становится недостижимым и устраняется.

---

## 4. Lowering: YADRO → MIR

| Конструкция | MIR |
|---|---|
| `let` / `var` | объявление места + `StorageLive` + присваивание |
| `const` | вычисление на этапе компиляции, места нет |
| `+ - * **`, унарный `-` | `BinOp` + `Assert` (если обязательство не снято) |
| `/ % div mod` | `Assert(делитель ≠ 0)` + `BinOp` |
| `a[i]` | `Assert(i < Len(a))` + проекция `a[i]` |
| `as` | `Cast(kind, op)` |
| `if / elsif / else` | `SwitchInt` / цепочка блоков |
| `match` | дерево решений → `SwitchInt` по тегу/литералу |
| `while` | заголовок + условие + тело + обратное ребро |
| `repeat … until` | тело + условие + обратное ребро |
| `for x in e` | десугаринг в `next()`-цикл с `match` по `Option` |
| `break` / `continue` | `Goto` |
| `return` | присваивание `_0` + `Return` |
| вызов функции | `Call(fn, args, effects)` |
| обобщённый вызов | вызов мономорфизованного экземпляра |
| замыкание | структура окружения + функция; захват по `Ref` или `Move` |
| метод на конкретном типе | прямой `Call` (девиртуализация по построению) |
| метод через `dyn` | загрузка из vtable + `IndirectCall` |
| апкаст `&D → &B` | тождество указателя, инструкций нет |
| **`e is P` (тест варианта)** | **`Ref` скрутиния + `Discriminant` + `SwitchInt`; binder'ы - `Ref` с регионом, ограниченным положительным продолжением (PB-2, PB-3, O-13)** |
| **`if e is P and Q:`** | **вложенный `match`: проекции binder'ов как `Ref(region, immut, place.proj)`, затем тест `Q` в положительной ветви** |
| литерал структуры | `Aggregate` |
| доступ к полю | проекция `place.field` |
| перемещение | `Move(place)`, источник мёртв статически |
| `del x` | `Drop(x)` + `StorageDead` |
| выход области | цепочка `Drop` в обратном порядке |
| `arena a:` | `RegionBegin('a)` … `ArenaAlloc` … `RegionEnd('a)` |
| `gc[T]` создание / клон / разрушение | `RcAlloc` / `RcInc` / `RcDec` |
| `gc_weak.upgrade()` | `RcUpgrade` → `Option` |
| `r?` | `Discriminant` + `SwitchInt`; ветка `Err` → `Return` (при несовпадении типов - `Call` `From::from`) |
| `opt else d` | `SwitchInt` по тегу `Option`, `d` только в ветке `None` |
| интерполяция строки | `Format(args)` |
| `panic` / `unwrap` | `Assert`/`Abort` с эффектом `panic` |
| `async fun` | трансформация в конечный автомат: структура состояния + `resume` |
| `await t` | сохранение состояния + `Suspend` |
| `detach(t)` | `Call` с эффектом `spawn` |
| `asm(...)` | `InlineAsm` |
| `extern fun` | `Call` с ABI-атрибутами |
| `spec` / ghost | аннотации; стираются до кодогенерации |
| refinement-приведение | снятое обязательство либо `Assert` (PT) |

---

## 5. Lowering: MIR → LLVM IR

| MIR | LLVM IR |
|---|---|
| локальные места | `alloca` **в entry-блоке**; `mem2reg`/`SROA` продвигает в SSA |
| `BinOp` целочисленный | `add/sub/mul`; флаги `nsw/nuw` **только** при снятом обязательстве |
| `/` `div` | `sdiv` / `udiv` по знаковости типа; floor-коррекция для `div`/`mod` |
| сдвиги | `shl` / `ashr` / `lshr` |
| битовые | `and` / `or` / `xor` |
| float-операции | `fadd/fsub/fmul/fdiv` **без fast-math флагов** |
| `Cast` | `sext/zext/trunc/fpext/fptrunc/fptosi/fptoui/sitofp/uitofp/bitcast` |
| `Aggregate` | `insertvalue` либо `memcpy` из константы |
| проекция поля/индекса | `getelementptr` с явным типом (opaque `ptr`) |
| `Ref` / `AddrOf` | указатель; адресные пространства цели при необходимости |
| `Call` прямой | `call` с атрибутами; `nounwind` всегда |
| `IndirectCall` | `load` указателя из vtable + `call` |
| vtable | `private unnamed_addr constant` глобал |
| строковый литерал | `private unnamed_addr constant` |
| `RcInc/RcDec` (неатомарный) | `load/add/store` |
| `RcInc/RcDec` (`gsync`) | `atomicrmw` с явным порядком |
| `ArenaAlloc` / `RegionEnd` | вызовы рантайма (§9) |
| `Drop` | вызов мономорфизованного деструктора, затем освобождение |
| `Assert` | `icmp` + `br` в блок трапа |
| `Abort` | `call __yadro_trap(code)` или `__yadro_panic(msg)` `noreturn cold` + `unreachable` |
| `SwitchInt` | `switch` |
| `Goto` / `Return` | `br` / `ret` |
| `StorageLive/Dead` | `llvm.lifetime.start/end` |
| `InlineAsm` | inline asm с ограничениями цели |
| `Suspend` | сохранение в структуру состояния + `ret` токена задачи |
| эффекты функции | метаданные/атрибуты для пост-проверок P-5 |

**Правила бэкенда.** `triple` и `data_layout` ОБЯЗАНЫ быть установлены до любых оптимизаций (L-8). Unwind-таблицы не генерируются (`panic = abort`, L-7). Функции, помеченные как чувствительные к времени, ОБЯЗАНЫ получать `optnone` и барьеры против переупорядочивания.

---

## 6. Оптимизационный контракт

### 6.1 Разрешённые проходы

`mem2reg`, `SROA`, `instcombine`, `simplifycfg`, `GVN`, `SCCP`, `DCE/ADCE`, `LICM`, ограниченная размотка циклов, инлайнинг, `jump-threading`, `tailcallelim`, `memcpyopt`, векторизация (кроме `optnone`-функций), реассоциация **целочисленных** операций.

### 6.2 Запрещённые трансформации

| Запрет | Основание |
|---|---|
| fast-math, `reassoc`/`contract` над float | IV.1, L-9 |
| ослабление или удаление atomic-операций и их порядков | IV.1 |
| удаление `volatile`, inline asm, барьеров побочных эффектов | III.3 |
| введение спекулятивных загрузок, создающих гонки | I.1 |
| введение вызовов вне whitelist (§6.3) | II.1 |
| флаги UB (`nsw`, `nuw`, `exact`, `inbounds`) без снятого обязательства | I.2 |

### 6.3 Пост-проверки LLVM IR (реализуемые)

| ID | Проверка | Ур. |
|---|---|---|
| P-1 | Не появились вызовы внешних символов вне whitelist (`memcpy`, `memmove`, `memset`, `lifetime.*`, символы `libyadro_rt`, объявленные `extern`) | SC |
| P-2 | Множество atomic-операций не сократилось, порядки не ослаблены | SC |
| P-3 | На float-инструкциях нет fast-math флагов | SC |
| P-4 | `volatile`, inline asm и барьеры сохранены | SC |
| P-5 | Метаданные эффектов функций сохранены | SC |
| **P-6** | Инструкции, порождённые из MIR-узлов с **неснятыми** обязательствами, помечаются метаданными `!yadro.obligation`. P-6 проверяет отсутствие UB-флагов (`nsw`, `nuw`, `exact`, `inbounds`) **только на инструкциях, несущих эту метку**. Флаги, выведенные оптимизатором локальным доказательством на прочих инструкциях, допустимы: они обоснованы. Основная гарантия сохранения семантики - **D-6**, а не P-6 | SC |

Нарушение пост-проверки - дефект конфигурации проходов, а не ошибка пользователя; диагностика `P_CONSTRAINT_VIOLATED` указывает проход и инструкцию.

### 6.4 Детерминизм и воспроизводимость

| ID | Требование |
|---|---|
| D-1 | Порядок проходов фиксирован и версионирован вместе с компилятором |
| D-2 | Обход структур компилятора детерминирован (никакого влияния хеш-сидов процесса) |
| D-3 | В артефактах нет временных меток, абсолютных путей сборки, случайных идентификаторов |
| D-4 | Манглинг детерминирован (L-5) |
| D-5 | Повторная сборка того же входа даёт байт-идентичный артефакт |
| D-6 | Наблюдаемое поведение программы идентично на `-O0…-O3` (дифференциальные тесты) |

---

## 7. Верификационная развилка: MIR → VIR

MIR - единственная точка порождения VIR. Обязательства (pre/post/invariant/decreases) генерируются из аннотаций до стирания. Ghost-места участвуют только в VIR. Результаты пруверов возвращаются как **факты снятия обязательств**: снятое обязательство удаляет соответствующий `Assert` из MIR. Подробности - 26.1.5.

Компилятор ОБЯЗАН поддерживать режим, в котором недоказанные обязательства остаются `Assert`-ами и попадают в `--report-unproven-checks` (RPT).

---

## 8. Бэкенды

### 8.1 Интерфейс

```python
class Backend(Protocol):
    name: str
    llvm_version: str | None
    def supports(self, target: Target) -> bool: ...
    def compile(self, mir: MirModule, target: Target,
                opt: OptLevel, emit: Emit) -> Artifact: ...
    def jit(self, mir: MirModule) -> JitHandle | None: ...
```

### 8.2 Реализации

| Бэкенд | Механизм | Назначение |
|---|---|---|
| `MlirBackend` | in-process через llvmlite | быстрый цикл разработки, JIT, отладка |
| `ToolchainBackend` | печать `.ll` + внешние `opt`/`llc`/`clang` | актуальная версия LLVM, экзотические цели, дифференциальные тесты |

Оба бэкенда ОБЯЗАНЫ проходить один и тот же конформанс-suite. Расхождение результатов - дефект реализации.

### 8.3 Цели v1 и capability-матрица

| Цель | LlvmLite | TextIR | Статус |
|---|---|---|---|
| `x86_64-linux` | обязателен | обязателен | ядро |
| `aarch64-linux` | если таргет собран | обязателен | ядро |
| `wasm32-mvp` | если таргет собран | обязателен | ядро |
| GPU, `wasm32+gc` | - | - | вне области, 26.1.7 / 26.1.9 |

Наличие таргета в сборке llvmlite ОБЯЗАНО проверяться на старте; при отсутствии драйвер автоматически переключается на `TextIRBackend` с явным сообщением.

### 8.4 Версионная политика LLVM

Upstream LLVM **не имеет** релизов LTS; формулировка прежней редакции отменяется. Политика: версия LLVM закрепляется на релиз компилятора; поддерживаются текущая и предыдущая мажорные версии; `LlvmLiteBackend` наследует график llvmlite, `TextIRBackend` отслеживает актуальную версию. Обновление допускается только при полном прохождении конформанса и дифференциальных тестов.

---

## 9. Рантайм `libyadro_rt`

Минимальный набор символов (стабильный ABI):

| Символ | Назначение |
|---|---|
| `__yadro_trap(code)` | трап недоказанного обязательства, `noreturn` |
| `__yadro_panic(msg)` | явная паника, `noreturn` |
| `__yadro_alloc(size, align)` / `__yadro_free` / `__yadro_realloc` | аллокатор |
| `__yadro_arena_alloc(a, size, align)` / `__yadro_arena_release(a)` | арены |
| `__yadro_rc_alloc` / `__yadro_rc_inc` / `__yadro_rc_dec` / `__yadro_rc_upgrade` | RC-куча |

Рантайм не содержит сборщика с трассировкой, unwinder'а и глобального изменяемого состояния, кроме аллокатора. Аллокатор подменяем через явную конфигурацию сборки.

**Разделение символов:** трап обязательства (S-1…S-5, недоказанные) → `__yadro_trap(code)`; явная паника (`panic()`, `unwrap()`, `unreachable()`) → `__yadro_panic(msg)`. Оба `noreturn cold`, завершение через abort. Unwind-таблиц нет, деструкторы не выполняются.

---

## 10. Драйвер и CLI

```
yadro check <file>              # только SC-проверки, без кодогенерации
yadro compile <file> -o <out>   # полная компиляция
yadro build                     # сборка пакета (резолвер YUPPI)
yadro verify <file>             # PT-обязательства (26.1.5)
yadro emit <stage> <file>       # ast|hir|mir|vir|obligations|llvm|asm|obj|bin
yadro test                      # конформанс + пользовательские тесты
```

| Флаг | Значение |
|---|---|
| `--target=<triple>` · `--backend=llvmlite\|text` · `-O0..-O3` | цель, бэкенд, оптимизация |
| `--verify=none\|check\|require\|certify` | уровень PT |
| `--report-unproven-checks` | отчёт RPT (доступен и в `compile`, и в `verify`) |
| `--verify-mir` | верификатор MIR после каждого прохода |
| `--prover=…` · `--timeout=<ms>` · `--memlimit=<MB>` · `--replay` | параметры верификации |
| `--report=human\|json` | формат вывода |
| `--constitution --explain <art>` | объяснение статьи |

Коды возврата: `0` успех, `1` SC-отказ, `2` PT-отказ, `3` внутренняя ошибка компилятора, `4` нарушение пост-проверки.

**Удалены:** `--stage=`, `--emit=`, `--dump-obligations`, `--dump-vir` → заменяются `yadro emit obligations` / `yadro emit vir`.

---

## 11. Stage0: план реализации (Python + llvmlite)

```
yadro/
  lexer.py  parser.py  ast.py
  hir.py  types.py  regions.py  borrow.py  effects.py
  mono.py
  mir.py  mir_build.py  mir_verify.py  mir_passes.py
  vir.py  obligations.py
  codegen/  backend.py  llvm_lite.py  text_ir.py  abi.py
  diagnostics.py  driver.py
  conformance/  runner.py
```

| Веха | Содержание | Критерий готовности |
|---|---|---|
| M0 | лексер + парсер + AST | конформанс-тесты §3, §5 языка проходят |
| M1 | HIR: типы, регионы, владение, эффекты | все SC-тесты T/O/R/S/F/H дают ожидаемые коды |
| M2 | MIR + верификатор | M-1…M-15 проверяются; печать детерминирована |
| M3 | кодогенерация: арифметика, ветвления, функции | `abs_diff`, `sum_to` исполняются через JIT и через `.ll` |
| M4 | владение в коде: drop, `del`, арены, RC | тесты на порядок разрушения и отсутствие утечек |
| M5 | классы, наследование, `dyn`, FFI ABI | дифференциальные ABI-тесты против clang |
| M6 | VIR + Why3, уровень `check` | обязательства генерируются, снятые убирают `Assert` |
| M7 | `wasm32-mvp` | те же тесты на второй цели |

Далее - self-hosting: переписывание фронтенда на YADRO, трёхстадийная сборка (stage0 → stage1 → stage2) с проверкой байт-идентичности stage1/stage2.

---

## 12. Дистрибуция, лицензии, supply chain

* LLVM распространяется под Apache 2.0 with LLVM Exceptions; текст лицензии и `NOTICE` ОБЯЗАНЫ входить в дистрибутив.
* Лицензия llvmlite - permissive (BSD-style); точный текст ОБЯЗАН быть включён в `NOTICE`.
* Использование товарного знака «LLVM» без разрешения ЗАПРЕЩЕНО.
* Проприетарные компоненты тулчейнов (например, `ptxas`) НЕ вендорятся; объявляются внешней зависимостью.
* Артефакты подписываются; сборки воспроизводимы (D-5); зависимости проверяются по контрольным суммам.

---

## 13. Конформанс

```
tests/conformance/<RULE_ID>/<case>.yad + .expected
tests/lowering/<construct>.yad + .mir.expected + .ll.expected
tests/determinism/          # D-1…D-6
tests/abi/                  # дифференциально против clang
tests/mir-verify/           # M-1…M-15, негативные кейсы
```

Правило без теста не считается нормативным. Обязательны: тесты идентичности поведения на `-O0…-O3`, тесты байт-идентичности повторной сборки, тесты совпадения результатов двух бэкендов.

---

## Приложение A. Явные не-цели

Компилятор **не обещает** и не должен обещать:

1. Проверку «отсутствия скрытого control flow» после оптимизаций LLVM.
2. Доказательство отсутствия divergent barriers (в общем случае неразрешимо) - 26.1.7.
3. Генерацию WASM GC через LLVM - 26.1.9.
4. Определение уникальности GC-ссылки в рантайме (`try_demote`) - 26.1.9.
5. Side-channel freedom без специальных мер (`optnone`, барьеры, отдельный бэкенд).
6. Сборку `cubin` без внешнего CUDA-тулчейна.

## Приложение B. Коды диагностик компилятора

`M_INVARIANT_VIOLATED`, `M_UNREACHABLE_BLOCK`, `M_EFFECT_LEAK`, `M_DOUBLE_DROP`,
`P_CONSTRAINT_VIOLATED`, `B_TARGET_UNAVAILABLE`, `B_BACKEND_MISMATCH`,
`D_NONREPRODUCIBLE`, `C_ABI_MISMATCH`, `ICE_INTERNAL`.

## Приложение C. Миграция с прежней 26.1.4

| Было | Стало |
|---|---|
| `YadroConstitutionPass` после генерации IR | проверки на HIR/MIR + пост-проверки P-1…P-6 |
| «LLVM 18.x (LTS)» | явная версионная политика без мифа об LTS |
| `--constitution=strict\|balanced\|permissive` | SC всегда; PT регулируется `--verify` |
| «детерминизм между уровнями оптимизации» как проверка прохода | D-6 как дифференциальный тест |
| фронтенд C++/YADRO | stage0 Python + llvmlite, затем self-hosting |
| Cranelift как альтернатива в пайплайне | вне v1; TextIRBackend как вторая реализация |
| `Drop(place, target)` как терминатор | `Drop(place)` только statement |
| P-6: запрет всех UB-флагов | P-6: scoped по `!yadro.obligation` |
| `__yadro_panic` единственный символ | `__yadro_trap(code)` + `__yadro_panic(msg)` |
| `yadro emit --stage=mir`, `--dump-obligations` | `yadro emit mir`, `yadro emit obligations` |

## Приложение D. Открытые вопросы

Интерфейс аллокатора и его подмена; модель памяти потоков и акторов; границы CTFE; формат отладочной информации (версия-зависимое представление в LLVM); политика LTO; инкрементальная компиляция и кэш MIR.
