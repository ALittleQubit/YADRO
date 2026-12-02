# YUP 26.1.1 - YADRO Core Language Specification

| Поле | Значение |
|---|---|
| **YUP ID** | 26.1.1 |
| **Title** | YADRO Core Language Specification |
| **Version** | 0.3.1-draft |
| **Status** | Proposed (normative) |
| **Author** | CyrOil |
| **Supersedes** | YADRO Language Specification v0.2.0 alpha; 26.1.1 v0.3.0-draft |
| **Governs** | синтаксис, типы, память, эффекты, layout, наследование, верификацию ядра |
| **Constitutional Alignment** | YUP 26.1.3, Articles I-VI |
| **Depends on** | 26.1.3 (Конституция) |
| **Companion YUPs** | 26.1.2 (YUPPI), 26.1.4 (YadroCMP/MIR), 26.1.5 (верификация), 26.1.7 (GPU, exp), 26.1.9 (WASM GC, exp) |

## Abstract

Документ определяет ядро языка YADRO: лексическую структуру, нормативную грамматику, систему типов, единую региональную модель памяти, обязательства безопасности, систему эффектов, детерминированный layout и ABI, модель наследования и семантику верификационных аннотаций. Каждое правило имеет идентификатор и обязано иметь конформанс-тест.

---

## 0. Нормативные соглашения

**Термины.** ОБЯЗАН - требование к реализации; ЗАПРЕЩЕНО - программа отвергается; ДОЛЖЕН ОТКАЗАТЬ - компилятор выдаёт диагностику и прекращает компиляцию.

| Метка | Значение | Поведение |
|---|---|---|
| **SC** | safety-core | отказ всегда, независимо от флагов |
| **PT** | prove-tier | `check` → предупреждение; `require` → отказ; `certify` → сертификат |
| **RPT** | reporting | не ошибка; попадает в `--report-unproven-checks` |

`#[critical]` форсирует `require`. Формат диагностики: `КОД: сообщение` + локация; для эффектов - путь распространения.

---

## 1. Основания: журнал решений

| ID | Решение |
|---|---|
| D1 | Двухуровневая строгость: safety-core обязателен, контракты по уровням |
| D2 | Единая модель регионов; арена / RC / tracing - аллокаторы регионов |
| D3 | Синтаксис: отступы, `::`, `let`/`var`, `&`-сигилы, `div`/`**`, `spec`, `[T]`, ключевые слова-модификаторы, `use`, `match` |
| D4 | Фиксированные ширины; `int`≡`i64`, `float`≡`f64`; prove-or-trap |
| D5 | Эффекты: клауза в сигнатуре, отсутствие = pure, закрытое ядро с уточнениями, полиморфизм эффектов |
| D6 | Наследование: данные + поведение статически, `dyn` явно, контракты наследуются |
| D7 | `panic` = abort; prove-or-trap для границ; явные layout/ABI |
| D8 | v1 = native + `wasm32-mvp`; GPU и WASM GC - экспериментальные YUP |
| D9 | Stage0: Python + MLIR Python bindings; Backend abstraction поверх MLIR и внешнего toolchain. |
| D10 | Разделение нормативного и описательного; конформанс-suite нормативен |
| D11 | Идентификаторы Unicode (UAX#31), NFC, одна письменность, запрет конфузаблов и bidi |
| D12 | Паттерн-биндинги `is` допустимы в рантайм-условиях; связывание - заимствование |

---

## 2. Конституционное соответствие

| Статья | Механизм |
|---|---|
| I.1 | SC-правила обязательны; PT-обязательства §12 |
| I.2 | prove-or-trap §8 |
| I.3 | регионы в типах §7, эффекты в сигнатуре §9, refinement §6.6 |
| II.1 | нет неявных преобразований (T-1), нет drop-флагов (O-3), нет скрытого диспатча §11; запрет конфузаблов и bidi (§3.5) |
| II.2 | `#target`/`#cap`/`#link` §5.1; явность публичных границ |
| II.3 | `alloc` - эффект; `dyn` - явный тип; `unsafe`-обоснования |
| III.1 | мономорфизация, статический апкаст, полиморфизм эффектов |
| III.2 | детерминированный layout и C-ABI §10 |
| III.3 | `unsafe` + `#[justify]`, `asm`, `extern` |
| IV.1 | фиксированные ширины, детерминированный layout, порядок итерации, запрет fast-math, закреплённая версия Unicode (§3.5) |
| IV.2 | наследование контрактов H-5, замыкание эффектов F-1 |
| IV.3 | эффекты - часть сигнатуры §9 |
| V.P1-P4 | владение §7, трейты §11, `Result`/`?` §6.7, арены §7.3 |

---

## 3. Лексическая структура

### 3.1 Кодировка

Файл - UTF-8 без BOM, валидный; переводы строк нормализуются к `\n`. Расширение `.yad`.

**Сырые bidi-управляющие символы ЗАПРЕЩЕНЫ в любом месте файла**, включая комментарии и строковые литералы: U+061C, U+200E, U+200F, U+202A…U+202E, U+2066…U+2069 → `E_BIDI_CONTROL` (SC). В строках они записываются только escape-последовательностью `\u{…}`.

### 3.2 Отступы

* Отступ - только пробелы; табуляция в ведущем пробеле → `E_TAB` (SC).
* Лексер ведёт стек уровней: больше вершины → `INDENT`; меньше → по одному `DEDENT` на уровень; равно → ничего. В конце файла - `DEDENT` до нуля.
* Внутри `(` `[` `{` перевод строки и отступ не значимы; `INDENT`/`DEDENT` не порождаются.
* Вне скобок перенос разрешён, если строка заканчивается бинарным оператором или `,`; строка-продолжение обязана иметь отступ больше начала конструкции.
* Пустые строки и строки-комментарии игнорируются.

### 3.3 Комментарии

`//` до конца строки; `/* … */` - вложенные.

### 3.4 Запреты

`;` ЗАПРЕЩЁН. Более одного оператора на физической строке → `E_MULTI_STATEMENT`. Однострочные блоки ЗАПРЕЩЕНЫ, кроме случаев R3.

### 3.5 Идентификаторы (D11)

```ebnf
ident    = ( XID_Start | "_" ) { XID_Continue } ;
lifetime = "'" ident ;
```

| ID | Правило | Ур. |
|---|---|---|
| U-1 | Символы идентификатора - по UAX#31: `XID_Start` / `XID_Continue`, плюс `_` в начальной позиции. Иначе `E_INVALID_XID` | SC |
| U-2 | Идентификатор ОБЯЗАН быть в **NFC**. Автоматическая нормализация ЗАПРЕЩЕНА (II.1); ненормализованная форма → `E_NON_NFC` с подсказкой | SC |
| U-3 | Все символы идентификатора - одной письменности (UAX#24); `Common` и `Inherited` допускаются всегда. Смешение → `E_MIXED_SCRIPT` | SC |
| U-4 | Два различных идентификатора в одном модуле с равным UTS#39 skeleton → `E_CONFUSABLE`. Идентификатор, конфузабл с ключевым словом → `E_CONFUSABLE_KEYWORD` | SC |
| U-5 | Версия Unicode закрепляется на релиз компилятора и записывается в артефакт; таблицы XID/skeleton/script берутся только из неё (IV.1) | SC |
| U-6 | Ключевые слова - ASCII. Литералы чисел - только ASCII-цифры; Unicode `Nd` в литералах → `E_NON_ASCII_DIGIT` | SC |
| U-7 | Имя экспортируемого `extern "C"` символа - ASCII `[A-Za-z_][A-Za-z0-9_]*`; иначе `L_ABI_SYMBOL` | SC |
| U-8 | Манглинг (L-5) использует **длину в байтах** NFC-UTF-8 представления компонент пути | SC |

Нормализация строковых литералов НЕ выполняется: их содержимое сохраняется байт-в-байт.

### 3.6 Литералы

```ebnf
digit      = "0".."9" ;
hexdig     = digit | "a".."f" | "A".."F" ;
octdig     = "0".."7" ;
exp        = ( "e" | "E" ) [ "+" | "-" ] digit { digit } ;

int_lit    = dec | hex | bin | oct ;
dec        = digit { digit | "_" } [ int_suffix ] ;
hex        = "0x" hexdig { hexdig | "_" } [ int_suffix ] ;
bin        = "0b" ( "0" | "1" ) { "0" | "1" | "_" } [ int_suffix ] ;
oct        = "0o" octdig { octdig | "_" } [ int_suffix ] ;
int_suffix = ( "i" | "u" ) ( "8" | "16" | "32" | "64" | "128" | "size" ) ;
float_lit  = dec "." dec [ exp ] [ float_suffix ] | dec exp [ float_suffix ] ;
float_suffix = "f32" | "f64" ;
str_lit    = '"' { char } '"' | 'r"' { char } '"' | '"""' block_str '"""' ;
char_lit   = "'" char "'" ;
bool_lit   = "true" | "false" ;
unit_lit   = "(" ")" ;
literal    = int_lit | float_lit | str_lit | char_lit | bool_lit | unit_lit ;
char       = <любой Unicode scalar, кроме неэкранированного закрывающего кавычки> ;
block_str  = <любой текст до закрывающего '"""'> ;
```

Без суффикса целое имеет тип `int`, дробное - `float`. Интерполяция `"${expr}"` десугарится в вызовы форматирования. Многострочные строки дедентятся по общему ведущему отступу.

---

## 4. Операторы

### 4.1 Приоритет и ассоциативность (низкий → высокий)

| # | Оператор | Ассоц. | Назначение |
|---|---|---|---|
| −2 | `iff` | неассоц. | spec-only |
| −1 | `implies` | право | spec-only |
| 1 | `\|>` | лево | pipeline |
| 2 | `else` | неассоц. | Option-fallback |
| 3 | `..` `..=` | неассоц. | диапазон |
| 4 | `or` | лево | логическое ИЛИ |
| 5 | `and` | лево | логическое И |
| 6 | `not` (префикс) | - | логическое НЕ |
| 7 | `== != < > <= >= is` | неассоц. | сравнение, проверка варианта |
| 8 | `\|` | лево | bitwise OR |
| 9 | `^` | лево | bitwise XOR |
| 10 | `&` | лево | bitwise AND |
| 11 | `<< >>` | лево | сдвиги |
| 12 | `+ -` | лево | аддитивные |
| 13 | `* / % div mod` | лево | мультипликативные |
| 14 | `**` | право | степень |
| 15 | `- ~ & &mut await` (префикс) | - | унарные |
| 16 | `as` | лево | явное приведение |
| 17 | `. [] () ?` | лево | постфикс |

Для `is` правый операнд - `pattern`, а не `unary`.

### 4.2 Семантика

| Оператор | Семантика |
|---|---|
| `/` | целочисленное деление с усечением к нулю |
| `%` | остаток со знаком делимого |
| `div` | деление с округлением вниз |
| `mod` | остаток со знаком делителя |
| `**` | степень; для целых показатель ОБЯЗАН быть ≥ 0 (S-1) |
| `~` / `^` | побитовое НЕ / XOR |
| `and or not` | логические, с коротким замыканием |
| `is` | проверка варианта/формы, результат `bool`; связывает binder'ы паттерна (§6.8) |
| `a \|> f` | `f(a)`; `a \|> f(b)` → `f(a, b)` |
| `opt else d` | `Option[T]` × `T` → `T`; `d` вычисляется только при `None` |
| `r?` | ранний возврат `Err`/`None` (§6.7) |
| `&x`, `&mut x` | взятие заимствования |

Логический XOR для `bool` - `!=`. Операторы `@=`, `$=`, `>>>`, `<<<`, `nand` удалены; обмен - `swap(a, b)`.

---

## 5. Грамматика (нормативная, EBNF)

Нотация: `{ X }` - 0+, `[ X ]` - 0..1, `( X | Y )` - выбор.

### 5.1 Модуль

```ebnf
module      = { env_dir } { use_decl } { item } ;
env_dir     = "#" ( "target" | "link" | "cap" | "plugin" )
              NEWLINE INDENT { env_entry } DEDENT ;
env_entry   = ident "=" ( literal | array_lit ) NEWLINE ;
use_decl    = "use" path [ "as" ident ] NEWLINE
            | "use" path "::" "{" use_item { "," use_item } [ "," ] "}" NEWLINE ;
use_item    = ident [ "as" ident ] ;
path        = ident { "::" ident } ;
```

Файл = модуль; дерево каталогов = дерево модулей. Объявление `mod` отсутствует.

### 5.2 Элементы

```ebnf
item        = { attribute } [ visibility ]
              ( fn_decl | struct_decl | class_decl | enum_decl | trait_decl
              | impl_decl | spec_alias | spec_fun_decl | effect_set_decl | const_decl ) ;
visibility  = "pub" | "protected" | "private" ;
attribute   = "#[" ident [ "(" attr_args ")" ] "]" NEWLINE ;
attr_args   = attr_arg { "," attr_arg } ;
attr_arg    = [ ident ":" ] ( literal | path ) ;

fn_decl     = { fn_mod } "fun" ident [ generics ] "(" [ params ] ")"
              [ "->" type ] [ effects_clause ] [ where_clause ]
              ( ":" block | NEWLINE ) ;
fn_mod      = "async" | "const" | "total" | "unsafe"
            | "extern" [ "(" str_lit ")" ]
            | "open" | "final" | "sealed" | "override" ;
params      = param { "," param } [ "," ] ;
param       = self_param | named_param ;
self_param  = [ "&" [ "mut" ] ] "self" ;
named_param = [ "var" ] ident ":" type [ "=" expr ] ;

generics    = "[" g_param { "," g_param } "]" ;
g_param     = lifetime | "effect" ident | ident [ ":" bound ] ;
bound       = path { "+" path } ;
where_clause= "where" w_pred { "," w_pred } ;
w_pred      = ( ident | lifetime ) ":" bound ;

effects_clause  = "effects" "[" [ effect { "," effect } ] "]" ;
effect          = path ;
effect_set_decl = "effect_set" ident "=" "[" effect { "," effect } "]" NEWLINE ;

struct_decl = "struct" ident [ generics ] [ "(" params ")" ] [ where_clause ] ":" type_body ;
class_decl  = { class_mod } "class" ident [ generics ] [ "(" params ")" ]
              [ "extends" type ] [ where_clause ] ":" type_body ;
class_mod   = "open" | "sealed" | "final" | "actor" ;
enum_decl   = "enum" ident [ generics ] ":" NEWLINE INDENT [ spec_block ] { enum_case } DEDENT ;
enum_case   = "case" ident [ "(" type { "," type } ")" ] NEWLINE ;
trait_decl  = "trait" ident [ generics ] [ ":" bound ] ":" impl_body ;
impl_decl   = "impl" [ generics ] [ path [ generic_args ] "for" ] type
              [ where_clause ] ":" impl_body ;
spec_alias  = "spec" ident [ generics ] "=" type "where" spec_expr NEWLINE ;
spec_fun_decl = "spec" "fun" ident "(" [ params ] ")" "->" spec_type
                ":" NEWLINE INDENT spec_expr NEWLINE DEDENT ;
const_decl  = "const" ident ":" type "=" expr NEWLINE ;

type_body   = NEWLINE INDENT [ spec_block ] { field_decl | item } DEDENT ;
impl_body   = NEWLINE INDENT [ spec_block ] { item } DEDENT ;
field_decl  = [ visibility ] ( "let" | "var" ) ident ":" type [ "=" expr ] NEWLINE ;
```

Параметры в `struct X(...)` / `class X(...)` объявляют поля конструктора. Конструктор - `fun new(...) -> Self`; деструктор - `fun drop(&mut self)`. Отсутствие `->` эквивалентно `-> Unit`.

**Атрибуты по видам элементов и операторов** (SC, `E_ATTR_MISPLACED`):

| Атрибут | Допустим на |
|---|---|
| `#[derive(...)]`, `#[repr(...)]`, `#[critical]`, `#[test]` | элементы типа, функции |
| `#[justify("…")]` | `unsafe fun`, `unsafe:` блок, `asm`, `extern`, `axiom` |
| `#[ghost]` | `let` / `const` внутри тела |
| прочие | по объявлению плагина; неизвестный атрибут → `E_UNKNOWN_ATTR` |

### 5.3 Типы

```ebnf
type        = ref_type | slice_type | dyn_type | named_type | tuple_type
            | fn_type | unit_type | "Self" ;
unit_type   = "(" ")" ;
ref_type    = "&" [ lifetime ] [ "mut" ] type ;
slice_type  = "&" [ lifetime ] [ "mut" ] "[" type "]" ;
dyn_type    = "dyn" path [ generic_args ] ;
named_type  = path [ generic_args ] ;
generic_args= "[" t_arg { "," t_arg } "]" ;
t_arg       = type | int_lit | lifetime ;
tuple_type  = "(" type "," type { "," type } ")" ;
fn_type     = "fun" "(" [ type { "," type } ] ")" "->" type [ effects_clause ] ;
```

`()` и `Unit` - одно и то же; `()` - каноническая запись.

### 5.4 Блоки и контракты

```ebnf
block       = NEWLINE INDENT [ spec_block ] { stmt } DEDENT ;
spec_block  = "spec" ":" NEWLINE INDENT { spec_item } DEDENT ;
spec_item   = ( "requires" | "ensures" | "invariant" | "decreases" ) spec_expr NEWLINE
            | "modifies" place { "," place } NEWLINE
            | { attribute } [ "unsafe" ] "axiom" ident "(" [ params ] ")"
              ":" spec_expr NEWLINE ;
place       = ident { "." ident | "[" expr "]" } ;
```

`spec`-блок ОБЯЗАН быть первым в блоке. Обоснование аксиомы задаётся **только** атрибутом `#[justify("…")]`.

### 5.5 Спецификационный подъязык

Изолирован от рантайм-выражений: в нём нет `&`, `await`, `?`, замыканий, вызовов рантайм-функций (VIR-1).

```ebnf
spec_expr   = spec_unary { spec_binop spec_unary } ;
spec_binop  = "iff" | "implies" | "or" | "and" | "is"
            | "==" | "!=" | "<" | ">" | "<=" | ">="
            | "+" | "-" | "*" | "div" | "mod" ;
spec_unary  = [ "not" | "-" ] spec_postfix ;
spec_postfix= spec_primary { "." ident [ "(" spec_args ")" ] | "[" spec_expr "]" } ;
spec_args   = [ spec_expr { "," spec_expr } ] ;
spec_primary= ident | int_lit | bool_lit | "(" spec_expr ")" | quantifier
            | "old" "(" spec_expr ")" | "result" ;
quantifier  = ( "forall" | "exists" ) "(" binder { "," binder } ")" ":" spec_expr ;
binder      = ident ":" spec_type ;
spec_type   = "Int" | "Bool" | "Seq" "[" spec_type "]"
            | "Map" "[" spec_type "," spec_type "]" | "Set" "[" spec_type "]" | type ;
```

Для `is` в spec правый операнд - `pattern`; binder'ы подчиняются R9.

### 5.6 Операторы

```ebnf
stmt        = { attribute }
              ( let_decl | var_decl | const_decl | assign | if_stmt | match_stmt
              | for_stmt | while_stmt | repeat_stmt | return_stmt | break_stmt
              | continue_stmt | del_stmt | arena_stmt | unsafe_stmt | asm_stmt
              | expr_stmt ) ;

let_decl    = "let" pattern [ ":" type ] [ "=" expr ] NEWLINE ;
var_decl    = "var" ident [ ":" type ] [ "=" expr ] NEWLINE ;
assign      = lvalue assign_op expr NEWLINE ;
assign_op   = "=" | "+=" | "-=" | "*=" | "/=" | "%=" | "<<=" | ">>=" | "&=" | "|=" | "^=" ;
lvalue      = ident { "." ident | "[" expr "]" } ;

if_stmt     = "if" expr ":" block { "elsif" expr ":" block } [ "else" ":" block ] ;
match_stmt  = "match" expr ":" NEWLINE INDENT { case_block } DEDENT ;
case_block  = "case" pattern [ "if" expr ] ":" block ;
for_stmt    = "for" pattern "in" expr ":" block ;
while_stmt  = "while" expr ":" block ;
repeat_stmt = "repeat" ":" block "until" expr NEWLINE ;
return_stmt = "return" [ expr ] NEWLINE ;
break_stmt  = "break" NEWLINE ;
continue_stmt = "continue" NEWLINE ;
del_stmt    = "del" expr NEWLINE ;
arena_stmt  = "arena" ident ":" block ;
unsafe_stmt = "unsafe" ":" block ;
asm_stmt    = "asm" "(" str_lit { "," str_lit } ")" ":" NEWLINE INDENT { asm_operand } DEDENT ;
asm_operand = ( "output" | "input" ) "(" str_lit ")" expr NEWLINE ;
expr_stmt   = ( call | await_expr ) NEWLINE ;
call        = postfix "(" args ")" ;
await_expr  = "await" unary ;
```

Выражение без вызова не является оператором → `E_UNUSED_EXPR`.

### 5.7 Выражения и замыкания

```ebnf
expr        = unary { binop unary } ;
binop       = "|>" | "else" | ".." | "..=" | "or" | "and"
            | "==" | "!=" | "<" | ">" | "<=" | ">=" | "is"
            | "|" | "^" | "&" | "<<" | ">>"
            | "+" | "-" | "*" | "/" | "%" | "div" | "mod" | "**" ;
unary       = ( "-" | "~" | "not" | "&" [ "mut" ] | "await" ) unary | postfix ;
postfix     = primary { "." ident [ "(" args ")" ] | "[" expr "]"
                      | "(" args ")" | "?" | "as" type } ;
primary     = literal | path | "self" | "(" expr ")" | tuple_lit | array_lit
            | brace_lit | struct_lit | closure | match_expr ;
args        = [ arg { "," arg } [ "," ] ] ;
arg         = [ ident ":" ] expr ;
tuple_lit   = "(" expr "," expr { "," expr } ")" ;
array_lit   = "[" [ expr { "," expr } [ "," ] ] "]" ;
brace_lit   = "{" "}" | "{:}" | "{" dict_entries "}" | "{" set_elems "}" ;
dict_entries= entry { "," entry } [ "," ] ;
set_elems   = expr { "," expr } [ "," ] ;
entry       = expr ":" expr ;
struct_lit  = path "{" [ field_init { "," field_init } [ "," ] ] "}" ;
field_init  = ident ":" expr | expr ;
closure     = [ "move" ] "fun" "(" [ params ] ")" [ "->" type ] [ effects_clause ]
              ":" ( expr | block ) ;
match_expr  = "match" expr ":" NEWLINE INDENT { case_expr } DEDENT ;
case_expr   = "case" pattern [ "if" expr ] ":" expr NEWLINE ;
```

`result`, `old`, `value` доступны **только** в spec-подъязыке (§5.5), не в рантайм-выражениях.

### 5.8 Паттерны

```ebnf
pattern     = "_" | ident | literal | range_pat
            | path [ "(" pattern { "," pattern } ")" ]
            | path "{" [ pat_field { "," pat_field } ] "}"
            | "(" pattern { "," pattern } ")"
            | "[" [ pattern { "," pattern } ] "]"
            | pattern "|" pattern ;
pat_field   = ident [ ":" pattern ] ;
range_pat   = literal ( ".." | "..=" ) literal ;
```

### 5.9 Разрешение неоднозначностей

| ID | Правило |
|---|---|
| R1 | `&` в позиции типа - заимствование; в префиксной позиции выражения - взятие ссылки; инфиксно - bitwise AND. Позиция типа: после `:`, `->`, `as`, внутри `[...]` типа |
| R2 | `[` после выражения - индексация; в позиции типа - аргументы конструктора |
| R3 | Армы одного `match` однородны: все `case p: expr` либо все `case p:` + блок → иначе `E_MIXED_ARMS`. Выражение-тело допустимо только для арм `match` и замыканий |
| R4 | `else` в начале строки на уровне `if` - часть if-конструкции; внутри выражения - Option-fallback |
| R5 | `else`-fallback нельзя смешивать с `and`/`or` без скобок |
| R6 | `{` после пути - литерал структуры; `{` в начале выражения - dict/set. Все элементы однородны: либо все `k: v`, либо все без `:` → иначе `E_MIXED_BRACE`. `{}` - пустое множество, `{:}` - пустой словарь |
| R7 | `<` `>` - только сравнение; обобщения используют `[...]` |
| R8 | Замыкание с блочным телом - только в позиции оператора; внутри аргументных скобок - только выражение-тело |
| R9 | Binder'ы паттерна в `is` видны в положительном продолжении (§6.8) |

---

## 6. Система типов

### 6.1 Примитивы

| Тип | Размер | Выравнивание | LLVM |
|---|---|---|---|
| `bool` | 1 (в SSA `i1`) | 1 | `i1` / `i8` |
| `i8` `u8` | 1 | 1 | `i8` |
| `i16` `u16` | 2 | 2 | `i16` |
| `i32` `u32` | 4 | 4 | `i32` |
| `i64` `u64` | 8 | 8 | `i64` |
| `i128` `u128` | 16 | 16 | `i128` |
| `isize` `usize` | ширина указателя цели | то же | по цели |
| `f32` `f64` | 4 / 8 | 4 / 8 | `float` / `double` |
| `char` | 4 | 4 | `i32`, Unicode scalar |
| `Unit` / `()` | 0 | 1 | `{}` |
| `int` ≡ `i64`, `float` ≡ `f64` | 8 | 8 | алиасы навсегда |

Суррогатные кодовые точки в `char` ЗАПРЕЩЕНЫ.

### 6.2 Составные типы

| Тип | Владение | Описание |
|---|---|---|
| `array[T, N]` | владеющий | фиксированный размер, `N` - compile-time |
| `darray[T]` | владеющий | динамический массив |
| `string` | владеющий | UTF-8, инвариант валидности |
| `dict[K,V]`, `set[T]` | владеющий | порядок итерации = порядок вставки |
| `vector[T, N]` | владеющий | SIMD |
| `(T, U, …)`, `()` | владеющий | кортеж, Unit |
| `struct` / `class` / `enum` | владеющий | пользовательские |
| `&'a T`, `&'a mut T` | заимствование | тонкий указатель |
| `&'a [T]`, `&'a mut [T]` | заимствование | срез |
| `gc[T]`, `gsync[T]`, `gc_weak[T]` | владеющая ручка | RC-куча |
| `dyn Trait` | fat pointer | динамический диспатч |
| `Option[T]`, `Result[T,E]` | владеющий | алгебраические типы `std` |

### 6.3 Правила типов

| ID | Правило | Ур. |
|---|---|---|
| T-1 | Неявных числовых преобразований нет; только `as` | SC |
| T-2 | Литерал без суффикса: `int`/`float`; в контексте конкретного числового типа принимает его, если представим | SC |
| T-3 | `int`/`float` не зависят от цели; `isize`/`usize` ЗАПРЕЩЕНЫ в наблюдаемых вычислениях `total const fun` | SC |
| T-4 | `spec S = T where P` даёт `S <: T`; `T → S` требует доказательства `P` | PT |
| T-5 | `Copy` - маркер: примитивы, кортежи/массивы из `Copy`, `#[derive(Copy)]` без `Drop`. Остальное - move | SC |
| T-6 | `Clone` даёт `fun clone(&self) -> Self effects[alloc]`; `.copy()` для `Copy` - тождество | SC |
| T-7 | Вывод локальный, двунаправленный; в публичных сигнатурах типы, регионы и эффекты явные | SC |
| T-8 | `Never` - внутренний тип расходящихся выражений; пользователем не записывается | - |
| T-9 | Тело функции обязательно, кроме `extern fun` и методов в `trait_decl` → иначе `T_BODYLESS_FN` | SC |

### 6.4 Приведения `as`

| Направление | Семантика | Обязательство |
|---|---|---|
| целое → более широкое | знаковое/беззнаковое расширение | - |
| целое → более узкое | усечение битов | - |
| знаковое ↔ беззнаковое той же ширины | переинтерпретация | - |
| целое → float | округление к ближайшему чётному | - |
| float → целое | усечение к нулю | вне диапазона / NaN → трап (S-5) |
| `bool` → целое | 0 / 1 | - |
| прочее | ЗАПРЕЩЕНО | SC |

### 6.5 Копирование

Неявное копирование - только для `Copy`. Всё остальное перемещается. Явное дублирование - `clone()` с эффектом `alloc`.

### 6.6 Refinement-типы

```
spec PositiveInt    = int    where value > 0
spec NonEmptyString = string where value.len() > 0
```

`value` - единственный binder. Переход к runtime-типу требует доказательства (PT).

### 6.7 Ошибки

* `Result[T,E]`, `Option[T]` - алгебраические типы `std`. Исключения ЗАПРЕЩЕНЫ.
* `r?` на `Result` требует возврата `Result[_, E2]`, где `E` конвертируется в `E2` через `trait From[T] { fun from(T) -> Self }`; при совпадении типов - тождество.
* `o?` на `Option` допустим в функции, возвращающей `Option`.
* `opt else d` - извлечение со значением по умолчанию.
* `match` ОБЯЗАН быть исчерпывающим (S-9).

### 6.8 Проверка варианта и паттерн-биндинги (D12)

```
if res is Ok(v) and v > 0:
    process(v)          // v: &T

while node is Some(n):
    node = n.next
```

| ID | Правило | Ур. |
|---|---|---|
| PB-1 | `e is P` - тест формы/варианта, результат `bool`; binder'ы `P` связываются | SC |
| PB-2 | Связывание - **заимствование** `&T`. Перемещение через `is` ЗАПРЕЩЕНО (`PB_MOVE_VIA_IS`); для move используется `match`. Скрутиний заморожен на время области видимости binder'ов | SC |
| PB-3 | Область видимости - положительное продолжение: правая часть `and`, then-ветвь `if`/`elsif`/`while`, тело арма `case … if guard`; в spec - также правая часть `implies`/`iff` | SC |
| PB-4 | Под `not` и в левой части `and`/`or` binder'ы недоступны. В правой части `or` binder'ы левой части недоступны (короткое замыкание). Под `or` binder доступен в продолжении, только если связан во **всех** альтернативах с одним типом → иначе `PB_OR_ASYMMETRIC` | SC |
| PB-5 | В else-ветви binder'ы условия недоступны → `PB_OUT_OF_SCOPE` | SC |
| PB-6 | В spec-выражениях binder'ы логические (модельные), без заимствований; эквивалентная явная форма - `exists (i: Int): …` | - |

---

## 7. Регионы и владение

### 7.1 Модель

Регион - лексическая область времени жизни, не куча. Виды: `'static`, регион кадра, именованный регион арены, регион разделяемой кучи.

| ID | Правило | Ур. |
|---|---|---|
| R-1 | `'a: 'b` по лексической вложенности; `'static: 'a` для всех `'a` | SC |
| R-2 | Регионы выводятся внутри тела; в публичных сигнатурах явные | SC |
| R-3 | `arena a:` вводит регион `'a`, ограниченный блоком; `a.alloc[T](v) -> &'a T` | SC |
| R-4 | Значение с регионом `'a` не покидает область `'a` | SC |
| R-5 | `gc[T]`, сообщения акторов и захват `spawn` требуют `T: 'static` | SC |
| R-6 | Арена принимает только drop-free типы | SC |
| R-7 | `gc[T]` - неатомарный RC; циклы через `gc_weak[T]`; `gsync[T]` - атомарный RC | SC |

### 7.2 Владение и заимствование

| ID | Правило | Ур. |
|---|---|---|
| O-1 | Ровно один владелец; присваивание и передача - move, если тип не `Copy` | SC |
| O-2 | После move источник мёртв → `O_USE_AFTER_MOVE` | SC |
| O-3 | Move симметричен по всем путям ветвления; runtime drop-флагов нет | SC |
| O-4 | Одновременно либо N `&T`, либо один `&mut T` | SC |
| O-5 | `'owner: 'borrow` | SC |
| O-6 | `&mut` reborrow замораживает исходное заимствование на время вызова | SC |
| O-7 | `del x` требует отсутствия живых заимствований и полной инициализации | SC |
| O-8 | Частичный move отслеживается по полям | SC |
| O-9 | Деструкторы - в обратном порядке объявления; при abort не вызываются | SC |
| O-10 | Замыкание захватывает по заимствованию; `move fun(...)` - по владению | SC |
| O-11 | `Send`/`Sync` выводятся структурно; `gc[T]` не `Send`; `gsync[T]` - `Send+Sync` при `T: Send+Sync` | SC |
| O-12 | Сообщение актора и захват `spawn` требуют `Send + 'static` | SC |
| O-13 | Binder'ы `is` - заимствования (PB-2); их регион ограничен положительным продолжением (PB-3) | SC |

### 7.3 Арены

```
fun build() -> Result[Unit, Error] effects[alloc]:
    arena a:
        let node: &'a Node = a.alloc[Node](Node{ value: 1 })
        process(node)
    return Ok(())
```

Вынос `&'a Node` за блок → `R_ARENA_ESCAPE`. Тип с деструктором в арене → `R_ARENA_DROP`.

### 7.4 Разделяемая куча

`gc[T]` создаётся явно, содержит только `'static`-данные. Подсчёт ссылок детерминирован. `gc_weak[T].upgrade()` возвращает `Option[gc[T]]`.

---

## 8. Обязательства безопасности

| ID | Операция | Обязательство | Ур. |
|---|---|---|---|
| S-1 | `+ - * **`, унарный `-` | результат представим; для целых `**` - показатель ≥ 0 | RPT |
| S-2 | `/ % div mod` | делитель ≠ 0; `MIN / -1` не переполняет | RPT |
| S-3 | `a[i]` | `i < len(a)` | RPT |
| S-4 | `<< >>` | сдвиг < ширины типа | RPT |
| S-5 | `float as int` | значение в диапазоне, не NaN | RPT |
| S-6 | разыменование `&T` | обеспечено R-5/O-5; рантайм-проверки нет | SC |
| S-7 | `total fun` | все обязательства сняты и доказана завершаемость | PT |
| S-8 | инициализация | definite initialization на всех путях | SC |
| S-9 | `match` | исчерпывающность; `sealed` - без `case _`, `open` - с `case _` | SC |
| S-10 | `panic()`, `unwrap()`, `unreachable()` | несут эффект `panic`; вставленные трапы - нет | SC |

**Подкоды трапов** (зонтичный RPT-код `S_UNPROVEN_CHECK`):

| Код | Обязательство |
|---|---|
| `S_OVERFLOW` / `S_UNDERFLOW` | переполнение сверху / снизу (S-1) |
| `S_DIV_ZERO` / `S_DIV_MIN` | делитель 0 / `MIN / -1` (S-2) |
| `S_BOUNDS` | индекс вне диапазона (S-3) |
| `S_SHIFT` | сдвиг ≥ ширины (S-4) |
| `S_FLOAT_CAST` | float→int вне диапазона / NaN (S-5) |
| `S_POW_NEG` | целочисленный `**` с отрицательным показателем (S-1) |

Явные формы без обязательств: `wrapping_*`, `saturating_*`, `checked_* -> Result`. Поведение ОБЯЗАНО быть идентичным на всех уровнях оптимизации.

---

## 9. Эффекты

### 9.1 Решётка

```
pure (∅)
├── alloc / dealloc
├── io        └── fs · net · console · ipc
├── nondet    └── time · random · gc · sched · race
├── suspend · spawn · atomic · panic
└── raw_mem · asm · ffi        (только под unsafe)
```

Уточнения - только подузлы существующих корней (`io::dom`). Объявив `io`, покрываешь `io::fs`.

### 9.2 Правила

| ID | Правило | Ур. |
|---|---|---|
| F-1 | Эффект функции = объединение эффектов тела и вызовов (fixpoint на SCC) | SC |
| F-2 | Объявленный набор ⊇ выведенного; иначе `F_UNDECLARED` с путём | SC |
| F-3 | Отсутствие клаузы = `pure`; для `pub` объявление обязательно | SC |
| F-4 | Эффекты `override` ⊆ эффектов базового метода | SC |
| F-5 | `dyn Trait`: объявленный набор - верхняя граница | SC |
| F-6 | `const fun` требует пустого набора | SC |
| F-7 | `#[critical]` запрещает `nondet` и требует `total` | SC |
| F-8 | `raw_mem`, `asm`, `ffi` - только под `unsafe` + `#[justify]` | SC |
| F-9 | `extern fun` без клаузы = ⊤; с клаузой - доверенное утверждение под `unsafe` | SC |
| F-10 | Эффект `io::x` без `#cap x` → `F_MISSING_CAPABILITY` | SC |
| F-11 | `async fun` - сахар: `effects[suspend]` + `Task[T]` | SC |
| F-12 | `Task[T]` линеен и must-use: `await t` либо `detach(t)` | SC |
| F-13 | `effect E` мономорфизируется; рантайм-цены нет | SC |
| F-14 | Уточнения наследуют классификацию корня | SC |

### 9.3 Наборы и полиморфизм

```
effect_set mem = [alloc, dealloc]

pub fun map[T, U, effect E](xs: darray[T], f: fun(T) -> U effects[E])
        -> darray[U] effects[E, mem]:
    var out: darray[U] = darray::with_capacity(xs.len())
    for x in xs:
        out.push(f(x))
    return out
```

### 9.4 Capabilities

Эффект - «что функция делает» (сигнатура); capability - «что модулю разрешено» (`#cap` + манифест). Обе проверки статические.

```
#cap
capabilities = ["fs", "console"]

#link
libs = ["libc.so.6"]
```

### 9.5 Unsafe

`unsafe` - гейт эффектов и операций. Каждое использование ОБЯЗАНО нести `#[justify("…")]`.

---

## 10. Layout и ABI

**L-1.** Layout детерминирован и не зависит от цели, кроме ширины указателя. Порядок полей - порядок объявления.

| Тип | Представление |
|---|---|
| `array[T,N]` | `[N x T]` |
| `darray[T]`, `string` | `{ ptr, usize len, usize cap }` |
| `&T`, `&mut T`, `gc[T]`, `gsync[T]`, `gc_weak[T]` | тонкий `ptr` |
| `&[T]` | `{ ptr, usize len }` |
| `dyn Trait` | `{ ptr data, ptr vtable }` |
| `enum` | `{ tag, payload }`; tag - минимальный `uN` |
| `Unit` / `()` | размер 0 |
| `struct` / `class` | поля по порядку; **vtable-указателя внутри объекта нет** |
| `dict`, `set` | непрозрачный агрегат; порядок вставки, фиксированный seed |

**Niche.** Применяется к `Option[P]`, где `P` - гарантированно ненулевой **тонкий** указатель: `&T`, `&mut T`, `gc[T]`, `gsync[T]`, `gc_weak[T]`; null = `None`. Для fat-указателей (`&[T]`, `dyn Trait`), `fn`-типов и вложенных `Option[Option[P]]` используется тег.

| ID | Правило | Ур. |
|---|---|---|
| L-2 | `#[repr(c)]` - C-layout; `#[repr(packed)]` - только под `unsafe` | SC |
| L-3 | Поля базового класса - префикс производного; апкаст = тождество указателя | SC |
| L-4 | Vtable `{ drop, size, align, методы }`; только при использовании `dyn` | SC |
| L-5 | Манглинг `_Y` + длина-префиксные компоненты модуля (байты NFC-UTF-8, U-8) + имя + 8-байтовый хеш сигнатуры; `extern "C"` - без манглинга, ASCII (U-7) | SC |
| L-6 | Передача агрегатов в FFI - по ABI цели; конформанс против clang | SC |
| L-7 | Трап обязательства → `__yadro_trap(code)`; явная паника → `__yadro_panic(msg)`. Оба `noreturn cold`, завершение через abort. Unwind-таблиц нет, деструкторы не выполняются | SC |
| L-8 | `data_layout` и `triple` - до любых оптимизаций | SC |
| L-9 | Оптимизационный контракт: fast-math ЗАПРЕЩЁН; набор проходов фиксирован | SC |

---

## 11. Наследование и полиморфизм

Наследование декомпозировано: **данные** (одиночное расширение, префиксный layout), **поведение** (мономорфизация, статический диспатч), **динамика** (только `dyn Base`).

| ID | Правило | Ур. |
|---|---|---|
| H-1 | Класс по умолчанию `final`; расширение - `open` или `sealed` | SC |
| H-2 | Наследование данных одиночное через `extends`; множественное - только трейты | SC |
| H-3 | Апкаст бесплатен; даункаст - через `is`/`match` | SC |
| H-4 | Slicing ЗАПРЕЩЁН; боксирование в `dyn Base` явно | SC |
| H-5 | `requires` не сильнее, `ensures` не слабее, инвариант базового сохраняется | PT |
| H-6 | Поля базового класса закрыты; доступ - через `protected` либо с обязательством восстановления инварианта | SC/PT |
| H-7 | Вызов `open`-метода из конструктора/деструктора → отказ | SC |
| H-8 | Переопределять можно только `open fun`, с обязательным `override` | SC |
| H-9 | Coherence: трейт или тип определён в текущем пакете; пересечения ЗАПРЕЩЕНЫ | SC |
| H-10 | `dyn`-совместимость: без обобщённых методов, без `Self` по значению, без `const fun` | SC |

### 11.2 Пример

```
pub open class Buffer(capacity: usize):
    private var data: darray[u8]
    spec:
        invariant data.len() <= capacity

    pub open fun push(&mut self, b: u8) -> Result[Unit, Full] effects[alloc]:
        spec:
            ensures result is Ok implies data.len() == old(data.len()) + 1
        if self.data.len() == self.capacity:
            return Err(Full())
        self.data.push(b)
        return Ok(())

final class RingBuffer extends Buffer:
    pub override fun push(&mut self, b: u8) -> Result[Unit, Full] effects[alloc]:
        spec:
            ensures result is Ok implies data.len() <= old(data.len())
        return Err(Full())

pub fun use_static(b: &Buffer) effects[alloc]:
    discard(b.push(0u8))

pub fun use_dynamic(b: dyn Buffer) effects[alloc]:
    discard(b.push(0u8))
```

### 11.3 Трейты

Трейты - единственный механизм ad-hoc полиморфизма. Обобщения мономорфизируются. Протокол итерации: `trait Iterator[T] { fun next(&mut self) -> Option[T] }`; `for x in e` десугарится в цикл с `next()`.

---

## 12. Верификация

| ID | Правило |
|---|---|
| V-1 | `spec`-блоки и ghost-переменные стираются до кодогенерации |
| V-2 | `old(e)` и `result` - только в `ensures`; `value` - binder refinement-типа |
| V-3 | Обязательства: предусловие на вызове, постусловие на всех путях, инвариант, `decreases` |
| V-4 | `--verify=none` отключает только генерацию обязательств; парсинг и типизация `spec` сохраняются |
| V-5 | `axiom` требует `unsafe` + `#[justify("…")]` и декларации в манифесте |
| V-6 | Ключ proof-кэша определяется PC-1 (26.1.5) |

Уровни: `none` · `check` (по умолчанию) · `require` · `certify`. `#[critical]` форсирует `require` и `total`. Ghost: `#[ghost] let snapshot: Int = acc`.

```
spec fun is_sorted(xs: &darray[int]) -> Bool:
    forall (i: Int, j: Int):
        0 <= i and i < j and j < xs.len() implies xs[i] <= xs[j]
```

---

## 13. Цели и модель компиляции

| Цель | Путь | Статус |
|---|---|---|
| `x86_64-linux`, `aarch64-linux` | MIR → LLVM IR → объектник | ядро |
| `wasm32-mvp` | MIR → LLVM IR (wasm32) | ядро |
| GPU | отдельные бэкенды | exp, 26.1.7 |
| `wasm32` + GC | прямой эмиттер MIR → Wasm | exp, 26.1.9 |

**13.2.** Конституционные проверки выполняются на **HIR и MIR**. LLVM отвечает за кодогенерацию и оптимизации в рамках L-9; на LLVM IR выполняются узкие пост-проверки P-1…P-6 (26.1.4 §6.3).

**13.3.** Реализация ОБЯЗАНА предоставлять:
1. MlirBackend — in-process MLIR lowering.
2. ToolchainBackend — текстовый .mlir/.ll pipeline через mlir-opt/mlir-translate/llc/clang.

---

## 14. Конформанс

```
tests/conformance/<RULE_ID>/<case>.yad + .expected
```

Правило без теста не считается нормативным. Обязательны: дифференциальные ABI-тесты против clang (L-6); тесты идентичности поведения на `-O0…-O3`; тесты детерминизма манглинга и layout; тесты лексера на NFC, смешение письменностей, конфузаблы и bidi (U-1…U-8); негативные тесты области видимости binder'ов (PB-3…PB-5).

---

## Приложение A. Ключевые слова

**Резервированные:**
`use as pub protected private fun const let var struct class enum trait impl extends open sealed final override async total unsafe extern actor move spec if elsif else match case for in while repeat until return break continue del arena asm is and or not div mod dyn await self Self true false effects effect_set effect`

**Контекстные (только внутри `spec`):**
`requires ensures invariant decreases axiom result value old modifies implies iff forall exists Int Bool Seq Map Set`

`justification` более не ключевое слово - обоснование задаётся атрибутом `#[justify("…")]`.

## Приложение B. Коды диагностик

| Группа | Коды |
|---|---|
| Лексика | `E_TAB`, `E_MULTI_STATEMENT`, `E_MIXED_ARMS`, `E_MIXED_BRACE`, `E_UNUSED_EXPR`, `E_ATTR_MISPLACED`, `E_UNKNOWN_ATTR` |
| Unicode | `E_INVALID_XID`, `E_NON_NFC`, `E_MIXED_SCRIPT`, `E_CONFUSABLE`, `E_CONFUSABLE_KEYWORD`, `E_BIDI_CONTROL`, `E_NON_ASCII_DIGIT` |
| Типы | `T_IMPLICIT_CONVERSION`, `T_LITERAL_RANGE`, `T_REFINEMENT_UNPROVEN`, `T_NOT_COPY`, `T_BODYLESS_FN` |
| Биндинги | `PB_OUT_OF_SCOPE`, `PB_MOVE_VIA_IS`, `PB_OR_ASYMMETRIC`, `PB_TYPE_MISMATCH` |
| Владение | `O_USE_AFTER_MOVE`, `O_ASYMMETRIC_MOVE`, `O_BORROW_CONFLICT`, `O_BORROW_OUTLIVES`, `O_DEL_WITH_BORROWS`, `O_PARTIAL_MOVE`, `O_NOT_SEND` |
| Регионы | `R_ARENA_ESCAPE`, `R_ARENA_DROP`, `R_NON_STATIC_IN_GC` |
| Безопасность | `S_UNPROVEN_CHECK` + подкоды §8, `S_UNINITIALIZED`, `S_NON_EXHAUSTIVE`, `S_TOTAL_UNPROVEN` |
| Эффекты | `F_UNDECLARED`, `F_OVERRIDE_WIDENS`, `F_MISSING_CAPABILITY`, `F_NONDET_IN_CRITICAL`, `F_CONST_IMPURE`, `F_TASK_DROPPED`, `F_UNSAFE_WITHOUT_JUSTIFY` |
| Layout/ABI | `L_PACKED_WITHOUT_UNSAFE`, `L_ABI_UNSUPPORTED`, `L_ABI_SYMBOL` |
| Наследование | `H_EXTENDS_FINAL`, `H_SLICING`, `H_DISPATCH_IN_CTOR`, `H_CONTRACT_WEAKENED`, `H_COHERENCE`, `H_NOT_DYN_SAFE` |

Коды верификации делегированы 26.1.5 (`OB_*`, `VIR_*`, `PR_*`, `PC_*`, `AX_*`, `TR_*`, `PK_*`).

## Приложение C. Миграция с v0.2.0

| Было | Стало |
|---|---|
| `int x = 10` | `let x: int = 10` |
| `mut u32 value` (параметр) | `var value: u32` |
| `std.core.cli` | `std::core::cli` |
| `#import` блок | `use …` |
| `temp<Type> fun f` | `fun f[Type]` |
| `fun[async]` / `fun[const]` / `fun[ffi]` | `async fun` / `const fun` / `extern fun` |
| `fun[class] m`, `sfun drop` | метод в `class`/`impl`, `fun drop` |
| `class[linear]` | удалено (все типы линейны) |
| `class[actor]` | `actor class` |
| `class Name(Parent)` | `class Name extends Parent` |
| `gc[Stringifiable]` | `dyn Stringifiable` |
| `switch` / `default` | `match` / `case _` |
| `~int positive = ~value > 0` | `spec PositiveInt = int where value > 0` |
| `\|` (floor div) | `div` |
| `^` (степень) | `**` |
| `or` (Option) | `else` |
| `nand`, bool `xor` | `not (a and b)`, `!=` |
| `@=` | `&x` |
| `$=` | `swap(a, b)` |
| `>>>`, `<<<` | `\|>` |
| `#[unsafe]` | `unsafe` + `#[justify("…")]` |
| `#[relaxed(reason=…)]` | `unsafe` + `effects[nondet::race]` + `#[justify]` |
| `#[fire_and_forget]` | `detach(task)` |
| `fun[non_deterministic(gc_collection)]` | `effects[nondet::gc]` |
| `requires_capabilities` | `#cap` |
| `arena: Arena = Arena.new()` | `arena a:` |
| `;`, несколько операторов на строке | удалено |
| `⇒` | `implies` |
| `justification:` | `#[justify("…")]` |
| ASCII-идентификаторы | Unicode UAX#31 (U-1…U-8) |

## Приложение D. Вне области действия

| Тема | YUP |
|---|---|
| MIR, lowering, бэкенды, оптимизационный контракт, CTFE | 26.1.4 |
| VIR, пруверы, proof-артефакты | 26.1.5 |
| Пакеты, резолвер, песочница, гранулярность `verified` | 26.1.2 |
| GPU | 26.1.7 |
| WASM GC | 26.1.9 |
| `std`, модель памяти потоков и акторов | отдельные YUP |

**Редакционные поправки к Конституции (26.1.3):** Pillar 2 `protocol` → `trait`; Article I.1 - разделить safety-core и prove-tier; Article III.1 - уточнить, что zero-cost относится к абстракциям, а не к недоказанным проверкам безопасности.
