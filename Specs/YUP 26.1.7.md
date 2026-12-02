# YUP 26.1.7 - GPU Target Specialization Standard

| Поле | Значение |
|---|---|
| **YUP ID** | 26.1.7 |
| **Title** | GPU Target Specialization Standard |
| **Version** | 0.3.1-draft |
| **Status** | Proposed (normative, experimental target) |
| **Author** | CyrOil |
| **Supersedes** | YUP 26.1.7 v0.2.0 (полностью) |
| **Governs** | типы GPU, адресные пространства, kernel/launch, атомики и scope, uniformity-анализ, per-backend пайплайны, capability-матрица |
| **Constitutional Alignment** | YUP 26.1.3, Articles I.1, I.3, II.1, II.2, II.3, III.2, III.3, IV.1, IV.2, IV.3 |
| **Depends on** | 26.1.1 (Core), 26.1.3 (Конституция), 26.1.4 (YadroCMP) |
| **Companion** | 26.1.2 (YUPPI), 26.1.5 (верификация), 26.1.9 (WASM GC) |

## Abstract

Документ определяет интеграцию GPU-целей (NVIDIA CUDA, AMD ROCm, SPIR-V OpenCL/Vulkan) в экосистему YADRO: систему типов с адресными пространствами, модель памяти host/device, семантику kernel/launch, дисциплину атомиков и барьеров, per-backend пайплайны компиляции и capability-матрицу. Документ **полностью переработан** относительно v0.2.0: удалены нереализуемые обещания (проверка barrier divergence в общем случае, `#gpu_host_callback`, cubin без `ptxas`), исправлены все эрраты в примерах, явно закодированы scope атомиков и uniformity-анализ, согласовано с v0.3.1 Core.

---

## 0. Нормативные соглашения

Термины ОБЯЗАН / ЗАПРЕЩЕНО / ДОЛЖЕН ОТКАЗАТЬ и уровни **SC / PT / RPT** наследуются из 26.1.1 §0. Правила этого документа имеют префиксы: `G-*` (типы GPU), `M-*` (модель памяти), `K-*` (kernel/launch), `A-*` (атомики и синхронизация), `U-*` (uniformity), `B-*` (бэкенды), `C-*` (capability), `X-*` (конформанс).

---

## 1. Конституционный мандат и реалистичные границы

### 1.1 Что обещает этот документ

| Статья | Механизм |
|---|---|
| I.1 | Статическая проверка адресных пространств, атомиков, uniformity для барьеров |
| I.3 | Адресное пространство закодировано в типе (`global[T]`, `shared[T]`, `local[T]`) |
| II.1 | Нет неявных transfer'ов между host и device; цена каждой операции видна в сигнатуре |
| II.2 | `#target gpu=...` - явная декларация; capability - явный whitelist |
| II.3 | `transfer_to_device` / `transfer_to_host` - явная цена (аллокация + копирование) |
| III.2 | Единая модель памяти YADRO расширяется адресными пространствами, а не заменяется |
| III.3 | Доступ к аппаратным интринсикам через `unsafe` + `#[justify]` |
| IV.1 | Детерминированный layout; float-атомарные редукции запрещены по умолчанию |
| IV.2 | Модулярная проверка capability; kernel-контракты видны в сигнатуре |
| IV.3 | Kernel launch - эффект `gpu_launch`; data transfer - эффект `io::device` |

### 1.2 Явные не-цели (отменены из v0.2.0)

| Было в v0.2.0 | Почему нереализуемо | Стало в v0.3.1 |
|---|---|---|
| Проверка «no data races» по умолчанию | Нет статической модели для произвольных GPU-программ | **Permission-типы** на области индексов + доказуемые affine-паттерны; остальное - через `#[relaxed(race)]` |
| Проверка «no divergent barriers» | В общем случае неразрешима | **Uniformity-анализ** для ограниченного подмножества; иначе явный `#[relaxed(divergence)]` |
| `#gpu_host_callback` | Нереализуем на Vulkan и в обычном CUDA (есть только `vprintf`) | Удалён |
| `gpu = ["cuda-12.4", "rocm-6.0"]` как один билд | Два разных host-runtime; диспетчеризация стоит денег | **Мономорфизация** выбора на этапе компиляции; отдельные артефакты per backend |
| «cubin» как прямой вывод LLVM | LLVM NVPTX выдаёт PTX, не cubin | **`ptxas`** - внешняя, не-вендоримая зависимость (legal-рамка) |
| `shared[Ray].alloc(256)` на хосте | Хост не аллоцирует shared-память устройства | `shared` - только через `extern` с размером на запуске или статический массив внутри kernel |
| `#[intrinsic("nvvm")]` | Не соответствует единому механизму `unsafe` + `#[justify]` | Унифицировано |
| `fun[gpu(kernel)]`, `fun[gpu]` | Не соответствует D3 (ключевые слова-модификаторы) | `#[kernel]`, `#[device]` атрибуты |
| `#gpu_sync_block()` как директива | Не соответствует D3 | `gpu::sync_block()` как обычная функция |
| `#[relaxed(reason = "...")]` | Удалён в D5 | `unsafe` + `#[justify("…")]` + `effects[nondet::race]` |
| `#[fire_and_forget]` | Удалён в D5 | `detach(task)` с эффектом `spawn` |
| `class[linear] GpuScene` | `class[linear]` удалён (все типы линейны) | `class GpuScene` |
| `requires_sync` + `shared_mem` в атрибутах + `config:` | Дублирование источников истины | Только в `config:` при launch |

---

## 2. Целевая декларация

### 2.1 Расширение `#target`

```
#target
arch = "x86-64"
gpu = "cuda-12.4"
gpu_arch = "sm_90"

#target
arch = "x86-64"
gpu = "rocm-6.0"
gpu_arch = "gfx1100"

#target
arch = "x86-64"
gpu = "spirv-compute-1.6"       // OpenCL-style
gpu_arch = "generic"

#target
arch = "x86-64"
gpu = "spirv-graphics-1.6"      // Vulkan
gpu_arch = "vulkan-1.3"
```

| Значение `gpu` | Бэкенд | Вывод |
|---|---|---|
| `cuda-X.Y` | LLVM NVPTX | PTX → `ptxas` → cubin |
| `rocm-X.Y` | LLVM AMDGPU | `.co` напрямую |
| `spirv-compute-X.Y` | SPIR-V backend | OpenCL kernel (capability `Kernel`) |
| `spirv-graphics-X.Y` | SPIR-V backend | Vulkan shader (capability `Shader` + descriptor sets) |

**Ключевое разделение:** SPIR-V `Kernel` capability **не принимается** Vulkan. Это два разных бэкенда с разными capability-матрицами.

### 2.2 Capability-матрица бэкендов

| Конструкция | CUDA | ROCm | SPIR-V Compute | SPIR-V Graphics |
|---|---|---|---|---|
| `global[T]` | + | + | + | + |
| `shared[T]` | + | + | + | + (workgroup) |
| `local[T]` | + | + | + | + (private) |
| `constant[T]` | + | + | + | + (push constant) |
| `unified[T]` | + (UVM) | + (HMM) | ❌ | ❌ |
| `gpu::atomic_*` | + | + | + | + (с ограничениями) |
| `gpu::sync_block()` | + | + | + | + |
| `gpu::sync_grid()` | + (sm_90+) | + | ❌ | ❌ |
| `gpu::sync_warp()` | + | + (wavefront) | + (subgroup) | + (subgroup) |
| Float atomics | + (non-det) | + (non-det) | + (non-det) | ❌ (запрещено) |
| Tensor cores | + (mma) | + (matrix) | ❌ | ❌ |
| Ray tracing | + (RT cores) | + (RT HW) | + (KHR_ray_tracing) | + |
| `#[kernel]` | + | + | + | ❌ (только `#[shader]`) |
| `#[shader]` | ❌ | ❌ | ❌ | + |

Попытка использовать недоступную конструкцию → `B_TARGET_UNSUPPORTED`.

### 2.3 Манифест `main.toml`

```toml
[package]
name = "raytracer-gpu"
version = "1.0.0"

[build]
targets = [
  "x86_64-linux+cuda-12.4",
  "x86_64-linux+rocm-6.0",
  "x86_64-linux+spirv-compute-1.6"
]

[gpu.features]
cuda = ["tensor-cores", "ray-tracing"]
rocm = ["matrix-core"]
spirv = ["subgroup-operations"]

[gpu.external_deps]
ptxas = ">=12.4"           # CUDA SDK, не вендорится
amd-llvm = ">=17.0"        # ROCm LLVM
```

| ID | Правило | Ур. |
|---|---|---|
| C-1 | `gpu` в `#target` ОБЯЗАН соответствовать capability-матрице §2.2 | SC |
| C-2 | Внешние зависимости (`ptxas`, `amd-llvm`) объявляются в манифесте, НЕ вендорятся | SC |
| C-3 | Multi-backend (`gpu = ["cuda", "rocm"]`) ЗАПРЕЩЁН в одном билде; мономорфизация на этапе компиляции | SC |
| C-4 | `spirv-compute` и `spirv-graphics` - разные цели, не смешиваются | SC |

---

## 3. Система типов GPU

### 3.1 Адресные пространства как типы

```
global[T]               //_device global memory, доступ из всех потоков
shared[T]               //per-block shared memory (fast SRAM)
local[T]                //per-thread private memory (registers/stack)
constant[T]             //read-only broadcast memory
unified[T]              //host/device accessible, managed migration (CUDA UVM / ROCm HMM)
```

| ID | Правило | Ур. |
|---|---|---|
| G-1 | Адресное пространство - часть типа; неявные переходы ЗАПРЕЩЕНЫ | SC |
| G-2 | `global[T]` - владеющий; при передаче в kernel - move | SC |
| G-3 | `shared[T]` - **не может быть параметром kernel**; только `extern` с размером на запуске или статический массив внутри kernel | SC |
| G-4 | `local[T]` - только внутри kernel; не может быть передан | SC |
| G-5 | `constant[T]` - read-only; запись ЗАПРЕЩЕНА | SC |
| G-6 | `unified[T]` - не zero-cost; page faults и миграция; требует `effects[io::device]` | SC |
| G-7 | Device-типы (`global`, `shared`, `local`, `constant`) имеют **урезанный набор методов** - только те, что доступны на устройстве | SC |
| G-8 | Host-функции (`cli.print`, `fs.read`) ЗАПРЕЩЕНЫ в device-контексте → `G_HOST_FN_ON_DEVICE` | SC |

### 3.2 Kernel-параметры и shared memory

**Ключевое исправление из v0.2.0:** `shared[T]` не может быть параметром kernel, потому что kernel-параметры живут в `.param`, а shared-память - это либо статический символ внутри kernel, либо extern-массив с размером, задаваемым при запуске.

```
// ПРАВИЛЬНО: shared как extern с размером на запуске
#[kernel]
fun reduce(
    input: global[darray[f32]],
    output: global[darray[f32]]
) effects[gpu_launch]:
    extern shared scratch: darray[f32]     // размер задаётся в config:
    let tid: u32 = gpu::thread_id()
    scratch[tid] = input[tid]
    gpu::sync_block()
    // ... reduction ...

// ПРАВИЛЬНО: shared как статический массив внутри kernel
#[kernel]
fun fixed_reduce(input: global[darray[f32]]) effects[gpu_launch]:
    let scratch: shared[array[f32, 256]]   // статический размер
    let tid: u32 = gpu::thread_id()
    scratch[tid] = input[tid]
    gpu::sync_block()
```

| ID | Правило | Ур. |
|---|---|---|
| G-9 | `shared` в параметрах kernel ЗАПРЕЩЕНА → `G_SHARED_AS_PARAM` | SC |
| G-10 | `extern shared` требует указания размера в `config:` при launch | SC |
| G-11 | Статический `shared` требует compile-time размера | SC |
| G-12 | Дублирование `shared_mem` в атрибутах функции и в `config:` ЗАПРЕЩЕНО; единый источник - `config:` | SC |

### 3.3 Device-функции vs kernel

```
#[device]                         // вызывается с устройства, не с хоста
fun trace_ray(scene: global[Scene], ray: Ray) -> Color:
    // ...

#[kernel]                         // точка входа, вызывается с хоста
fun raytrace_kernel(
    scene: global[Scene],
    output: global[Image]
) effects[gpu_launch]:
    let tid: u32 = gpu::thread_id()
    let ray: Ray = compute_ray(tid)
    let color: Color = trace_ray(scene, ray)
    output.store(tid, color)
```

| ID | Правило | Ур. |
|---|---|---|
| G-13 | `#[kernel]` - точка входа, вызывается через `launch`; возвращает `Unit` | SC |
| G-14 | `#[device]` - вызывается только из kernel или другой `#[device]`-функции | SC |
| G-15 | Вызов `#[device]` из хоста ЗАПРЕЩЁН → `G_DEVICE_FROM_HOST` | SC |
| G-16 | Вызов host-функции из `#[device]` или `#[kernel]` ЗАПРЕЩЁН → `G_HOST_FN_ON_DEVICE` | SC |
| G-17 | Рекурсия между `#[device]`-функциями разрешена; рекурсия в `#[kernel]` ЗАПРЕЩЕНА | SC |

### 3.4 Атомики и scope

В v0.2.0 атомики не имели scope - это бессмысленно на GPU, где scope определяет видимость операции.

```
enum GpuScope:
    Workgroup        // видимость в пределах блока
    Device           // видимость на устройстве
    System           // видимость на системе (host + device)

enum GpuMemoryOrder:
    Relaxed          // нет гарантий порядка
    Acquire          // синхронизация с предшествующими записями
    Release          // синхронизация с последующими чтениями
    AcqRel           // и то, и другое
    SeqCst           // полная последовательная согласованность

fun gpu::atomic_add(
    target: &mut global[i32],
    value: i32,
    scope: GpuScope = Device,
    order: GpuMemoryOrder = AcqRel
) -> i32 effects[atomic]:
    // ...
```

| ID | Правило | Ур. |
|---|---|---|
| A-1 | Все атомарные операции требуют явный `GpuScope` (дефолт `Device`) | SC |
| A-2 | `GpuMemoryOrder` для RMW - дефолт `AcqRel` (не `Acquire`, как в v0.2.0) | SC |
| A-3 | `Workgroup` scope допустим только для `shared[T]` | SC |
| A-4 | `System` scope требует `unified[T]` или явного `#[justify]` | SC |
| A-5 | Атомарные операции требуют выравнивания по размеру типа → `A_ATOMIC_ALIGNMENT` | SC |
| A-6 | **Float-атомарные редукции ЗАПРЕЩЕНЫ по умолчанию** (неассоциативность → нарушение IV.1) | SC |
| A-7 | Float-атомарные разрешены только под `unsafe` + `#[justify("…")]` + `effects[nondet::race]` | SC |

---

## 4. Модель памяти и переходы

### 4.1 Host → Device (transfer)

```
// Move: host-значение мёртв после transfer
fun transfer_to_device[T](host_val: T) -> global[T] effects[io::device, alloc]:
    // ...

// Copy: host-значение живо (требует Clone)
fun copy_to_device[T: Clone](host_val: T) -> global[T] effects[io::device, alloc]:
    // ...
```

| ID | Правило | Ур. |
|---|---|---|
| M-1 | `transfer_to_device` - move; host-источник мёртв (O-2) | SC |
| M-2 | `copy_to_device` требует `Clone`; цена - аллокация + копирование | SC |
| M-3 | Заимствования (`&T`) НЕ могут быть transfer'ованы; только владеющие значения | SC |
| M-4 | Все transfer'ы несут эффект `io::device` + `alloc` | SC |

### 4.2 Device → Host (transfer back)

```
fun transfer_to_host[T](device_val: global[T]) -> T effects[io::device, alloc]:
    // ...
```

| ID | Правило | Ур. |
|---|---|---|
| M-5 | `transfer_to_host` - move; device-значение мёртв | SC |
| M-6 | Transfer обратно требует явного вызова; неявного нет | SC |

### 4.3 Unified memory

```
// Unified memory: доступ с host и device, но не zero-cost
fun process_unified(data: unified[darray[f32]]) effects[io::device]:
    // host может читать/писать
    // device может читать/писать
    // page faults и миграция - скрытая цена
```

| ID | Правило | Ур. |
|---|---|---|
| M-7 | `unified[T]` доступен только при `cuda` или `rocm` (не SPIR-V) | SC |
| M-8 | `unified[T]` не zero-cost; требует `effects[io::device]` | SC |
| M-9 | Одновременный доступ с host и device без синхронизации → data race; требует `unsafe` + `#[justify]` | SC |

---

## 5. Kernel declaration и launch

### 5.1 Синтаксис kernel

```
#[kernel]
fun path_trace_kernel(
    scene: global[GpuScene],
    output: global[Image],
    thread_idx: u32,
    block_idx: u32
) effects[gpu_launch]:
    extern shared ray_pool: darray[Ray]     // размер в config:
    
    let global_idx: u32 = block_idx * 256 + thread_idx
    if global_idx >= output.width * output.height:
        return                               // ранний выход ДО sync_block
    
    let ray: Ray = generate_ray(global_idx, output)
    ray_pool[thread_idx] = ray
    gpu::sync_block()                        // все потоки в блоке достигают сюда
    
    let color: Color = trace_path(scene, ray_pool[thread_idx])
    output[global_idx] = color
```

**Критическое исправление из v0.2.0:** В v0.2.0 пример имел ранний `return` **до** `#gpu_sync_block()` - это divergent barrier (UB в CUDA). В v0.3.1 это либо:
- (а) Запрещено uniformity-анализом (если анализ включён),
- (б) Требует явного `#[relaxed(divergence)]` (если анализ выключен).

### 5.2 Launch с конфигурацией

```
// Launch возвращает Task[Unit] для синхронизации
let task: Task[Unit] = launch path_trace_kernel(
    device_scene,
    device_output
) config:
    grid_dim: (1024, 1024)
    block_dim: (256,)
    shared_mem: 4096                // размер extern shared
    stream: compute_stream

// Явная синхронизация
await task

// Или detach (fire-and-forget)
detach(task)                        // effects[spawn]
```

| ID | Правило | Ур. |
|---|---|---|
| K-1 | `launch` возвращает `Task[Unit]`; игнорирование требует `detach(task)` (F-12) | SC |
| K-2 | `config:` - единственный источник истины для `grid_dim`, `block_dim`, `shared_mem`, `stream` | SC |
| K-3 | `shared_mem` в `config:` ОБЯЗАН соответствовать размеру `extern shared` в kernel | SC |
| K-4 | `launch` несёт эффект `gpu_launch` | SC |
| K-5 | `await` на GPU-задаче требует `suspend` у вызывающего | SC |

### 5.3 Barrier divergence и uniformity

**Ключевое ограничение:** Проверка «все потоки достигают барьера» в общем случае неразрешима. Поэтому:

| Режим | Поведение |
|---|---|
| `--gpu-uniformity=strict` | Компилятор пытается доказать uniformity; не доказал → отказ |
| `--gpu-uniformity=relaxed` | Компилятор не проверяет; программист отвечает за корректность |
| `#[relaxed(divergence)]` | Явное разрешение divergent barrier для конкретного kernel |

```
// ПРАВИЛЬНО: все потоки достигают sync_block
#[kernel]
fun correct_kernel(data: global[darray[f32]]):
    let tid: u32 = gpu::thread_id()
    data[tid] = data[tid] * 2.0
    gpu::sync_block()                // все потоки здесь

// НЕПРАВИЛЬНО: divergent barrier (strict mode)
#[kernel]
fun divergent_kernel(data: global[darray[f32]]):
    let tid: u32 = gpu::thread_id()
    if tid < 128:                    // не все потоки
        gpu::sync_block()            // UB!

// ЯВНОЕ РАЗРЕШЕНИЕ: relaxed mode
#[kernel]
#[relaxed(divergence)]
#[justify("Все потоки в warp достигают барьера из-за warp-level синхронизации")]
fun relaxed_kernel(data: global[darray[f32]]):
    let tid: u32 = gpu::thread_id()
    if tid < 128:
        gpu::sync_block()            // OK с #[relaxed(divergence)]
```

| ID | Правило | Ур. |
|---|---|---|
| U-1 | `gpu::sync_block()` требует, чтобы все потоки в блоке достигали его на всех путях | SC |
| U-2 | `gpu::sync_grid()` требует, чтобы все блоки достигали его (только sm_90+ / gfx9+) | SC |
| U-3 | `gpu::sync_warp()` требует, чтобы все потоки в warp достигали его | SC |
| U-4 | В `strict` mode компилятор пытается доказать uniformity; не доказал → `U_DIVERGENT_BARRIER` | SC |
| U-5 | `#[relaxed(divergence)]` требует `unsafe` + `#[justify("…")]` | SC |
| U-6 | `#[relaxed(divergence)]` запрещён в `#[critical]`-функциях | SC |

---

## 6. Интеграция с YadroCMP

### 6.1 Per-backend пайплайны

**Ключевое исправление из v0.2.0:** Нет единого "GPU backend". Каждый target имеет свой пайплайн.

#### CUDA (NVIDIA)

```
MIR ──► LLVM NVPTX Backend ──► PTX Assembly
                                    ↓
                              ptxas (внешний, CUDA SDK)
                                    ↓
                              cubin
                                    ↓
                              Link with host code
```

| ID | Правило | Ур. |
|---|---|---|
| B-1 | LLVM NVPTX выдаёт PTX, не cubin | SC |
| B-2 | `ptxas` - внешняя зависимость, НЕ вендорится (legal) | SC |
| B-3 | Версия `ptxas` ОБЯЗАН соответствовать `gpu = "cuda-X.Y"` | SC |
| B-4 | Отсутствие `ptxas` → `B_PTXAS_NOT_FOUND` | SC |

#### ROCm (AMD)

```
MIR ──► LLVM AMDGPU Backend ──► .co (ELF object)
                                      ↓
                                Link with host code
```

| ID | Правило | Ур. |
|---|---|---|
| B-5 | LLVM AMDGPU выдаёт `.co` напрямую; `ptxas` не нужен | SC |
| B-6 | ROCm LLVM ОБЯЗАН быть версии, совместимой с `gpu = "rocm-X.Y"` | SC |

#### SPIR-V Compute (OpenCL)

```
MIR ──► SPIR-V Backend ──► .spv (capability Kernel)
                                ↓
                          Link with OpenCL runtime
```

| ID | Правило | Ур. |
|---|---|---|
| B-7 | SPIR-V Compute использует capability `Kernel` | SC |
| B-8 | SPIR-V Compute НЕ принимается Vulkan | SC |

#### SPIR-V Graphics (Vulkan)

```
MIR ──► SPIR-V Backend ──► .spv (capability Shader + descriptor sets)
                                ↓
                          Vulkan pipeline creation
```

| ID | Правило | Ур. |
|---|---|---|
| B-9 | SPIR-V Graphics использует capability `Shader` + descriptor sets | SC |
| B-10 | SPIR-V Graphics требует явного объявления bindings | SC |
| B-11 | `#[kernel]` ЗАПРЕЩЁН для SPIR-V Graphics; используется `#[shader]` | SC |

### 6.2 Capability-матрица бэкендов (сводная)

| Target | LLVM Backend | Внешние зависимости | Вывод |
|---|---|---|---|
| `cuda-X.Y` | NVPTX | `ptxas` (CUDA SDK) | PTX → cubin |
| `rocm-X.Y` | AMDGPU | ROCm LLVM | `.co` |
| `spirv-compute-X.Y` | SPIR-V | - | `.spv` (Kernel) |
| `spirv-graphics-X.Y` | SPIR-V | - | `.spv` (Shader) |

---

## 7. YUPPI-интеграция

### 7.1 Манифест

```toml
[package]
name = "gpu-primitives"
version = "2.1.0"

[gpu.targets]
cuda = { min_version = "12.0", architectures = ["sm_70", "sm_80", "sm_90"] }
rocm = { min_version = "6.0", architectures = ["gfx908", "gfx1100"] }
spirv = { version = "1.6", capability = "compute" }

[gpu.external_deps]
ptxas = ">=12.0"
amd-llvm = ">=17.0"

[exports.gpu_kernels]
raytrace = "src/kernels/raytrace.yad::raytrace_kernel"
reduction = "src/kernels/reduce.yad::reduce_kernel"
```

### 7.2 Дистрибуция

```
gpu-package.ymd/
├── main.toml
├── src/
│   └── kernels/
│       ├── raytrace.yad
│       └── reduce.yad
├── gpu_bin/
│   ├── cuda-sm_90/
│   │   ├── raytrace.cubin
│   │   └── reduce.cubin
│   ├── rocm-gfx1100/
│   │   ├── raytrace.co
│   │   └── reduce.co
│   └── spirv-compute-1.6/
│       ├── raytrace.spv
│       └── reduce.spv
├── checksum.sha256
└── SECURITY.md
```

---

## 8. Безопасность и границы

### 8.1 Тиры безопасности

| Tier | Аннотация | Гарантии | Конституционная основа |
|---|---|---|---|
| Safe GPU | (default) | Адресные пространства, атомики, uniformity (strict) | I.1 + I.3 |
| Relaxed GPU | `#[relaxed(race)]` / `#[relaxed(divergence)]` | БенIGN races, explicit divergence | III.3 |
| Unsafe GPU | `unsafe` + `#[justify]` | Raw pointers, inline PTX/ISA, bypass safety | III.3 |

### 8.2 Недетерминизм GPU

GPU вводит недетерминированное время выполнения и порядок атомарных операций.

```
// Функция с недетерминированным поведением ОБЯЗАНА декларировать эффект
fun measure_kernel_time() -> u64 effects[nondet::time, nondet::race]:
    let start: u64 = time::now()
    launch kernel(...) config: {...}
    await task
    return time::now() - start

// Детерминированная альтернатива: фиксированный порядок атомиков
fun deterministic_sum(data: global[darray[f32]]) -> f32 effects[gpu_launch]:
    // Использовать tree reduction с явным порядком, а не атомарные редукции
    // ...
```

| ID | Правило | Ур. |
|---|---|---|
| G-18 | Функции, запускающие kernel, ОБЯЗАНЫ нести эффект `gpu_launch` | SC |
| G-19 | Float-атомарные редукции требуют `effects[nondet::race]` | SC |
| G-20 | `#[critical]` запрещает `gpu_launch` и `nondet::race` | SC |

---

## 9. Пример: Constitutionally Verified GPU Application

```
use std::core::math
use std::gpu::kernel
use std::gpu::memory

#target
arch = "x86-64"
gpu = "cuda-12.4"
gpu_arch = "sm_90"

// Scene description (host memory)
struct Scene:
    let spheres: darray[Sphere]
    let light: Light

// Kernel input structure (device memory)
struct GpuScene:
    let spheres: global[darray[Sphere]]
    let light: Light

// Device function (вызывается с устройства)
#[device]
fun trace_path(scene: global[GpuScene], ray: Ray) -> Color:
    // ... path tracing logic ...
    return Color{0.0, 0.0, 0.0}

// Kernel (точка входа)
#[kernel]
fun path_trace_kernel(
    scene: global[GpuScene],
    output: global[Image]
) effects[gpu_launch]:
    extern shared ray_pool: darray[Ray]
    
    let global_idx: u32 = gpu::block_id() * 256 + gpu::thread_id()
    if global_idx >= output.width * output.height:
        return                               // ранний выход
    
    let ray: Ray = generate_ray(global_idx, output)
    ray_pool[gpu::thread_id()] = ray
    gpu::sync_block()                        // все потоки достигают сюда
    
    let color: Color = trace_path(scene, ray_pool[gpu::thread_id()])
    output[global_idx] = color

// Host-side orchestration
fun render_scene(host_scene: Scene, host_output: Image) -> Result[Unit, GpuError] effects[io::device, alloc]:
    // Transfer scene to device (ownership moves)
    let device_spheres: global[darray[Sphere]] = transfer_to_device(host_scene.spheres)?
    let device_scene: global[GpuScene] = transfer_to_device(GpuScene{
        spheres: device_spheres,
        light: host_scene.light
    })?
    
    // Transfer output buffer
    let device_output: global[Image] = transfer_to_device(host_output)?
    
    // Launch kernel with explicit configuration
    let render_task: Task[Unit] = launch path_trace_kernel(
        device_scene,
        device_output
    ) config:
        grid_dim: (ceil_div(host_output.pixels(), 256), 1)
        block_dim: (256,)
        shared_mem: 256 * size_of[Ray]()
    
    // Explicit synchronization
    await render_task?
    
    // Transfer result back to host
    host_output.copy_from_device(device_output)?
    
    // Device memory freed via ownership semantics
    return Ok(())
```

**Конституционные гарантии:**
- Все переходы между кучами явные (M-1…M-6).
- Адресные пространства закодированы в типах (G-1).
- Kernel launch - явный эффект `gpu_launch` (K-4).
- Barrier divergence проверен uniformity-анализом (U-4).
- Нет неявных transfer'ов (II.1).
- Нет скрытых синхронизаций (II.1).

---

## 10. Конформанс

```
tests/gpu/types/                # G-1…G-17
tests/gpu/memory/               # M-1…M-9
tests/gpu/kernel/               # K-1…K-5
tests/gpu/atomics/              # A-1…A-7
tests/gpu/uniformity/           # U-1…U-6
tests/gpu/backends/             # B-1…B-11
tests/gpu/capability/           # C-1…C-4
tests/gpu/examples/             # полные приложения
tests/gpu/negative/             # негативные кейсы
```

**Обязательные негативные тесты:**
- `shared[T]` как параметр kernel → `G_SHARED_AS_PARAM`
- Host-функция в device-контексте → `G_HOST_FN_ON_DEVICE`
- Float-атомарная редукция без `unsafe` → `A_FLOAT_ATOMIC_UNSAFE`
- Divergent barrier в strict mode → `U_DIVERGENT_BARRIER`
- Отсутствие `ptxas` для CUDA → `B_PTXAS_NOT_FOUND`
- SPIR-V Kernel для Vulkan → `B_TARGET_UNSUPPORTED`
- Multi-backend в одном билде → `C_MULTI_BACKEND`

---

## Приложение A. Коды диагностик

| Группа | Коды |
|---|---|
| Типы GPU | `G_SHARED_AS_PARAM`, `G_HOST_FN_ON_DEVICE`, `G_DEVICE_FROM_HOST`, `G_UNIFIED_UNSUPPORTED`, `G_LINEAR_IN_DEVICE` |
| Модель памяти | `M_BORROW_TRANSFER`, `M_UNIFIED_NO_SYNC`, `M_DOUBLE_TRANSFER` |
| Kernel/Launch | `K_CONFIG_MISMATCH`, `K_SHARED_MEM_MISMATCH`, `K_RECURSIVE_KERNEL`, `K_TASK_DROPPED` |
| Атомики | `A_ATOMIC_ALIGNMENT`, `A_FLOAT_ATOMIC_UNSAFE`, `A_SCOPE_MISMATCH`, `A_WORKGROUP_ON_GLOBAL` |
| Uniformity | `U_DIVERGENT_BARRIER`, `U_RELAXED_IN_CRITICAL`, `U_UNPROVEN_UNIFORMITY` |
| Бэкенды | `B_PTXAS_NOT_FOUND`, `B_TARGET_UNSUPPORTED`, `B_VERSION_MISMATCH`, `B_BACKEND_MISMATCH` |
| Capability | `C_MULTI_BACKEND`, `C_MISSING_DEP`, `C_SPIRV_MIXED` |

---

## Приложение B. Миграция с v0.2.0

| Было | Стало |
|---|---|
| `fun[gpu(kernel)]` | `#[kernel] fun` |
| `fun[gpu]` | `#[device] fun` |
| `#gpu_sync_block()` | `gpu::sync_block()` |
| `#gpu_thread_id()` | `gpu::thread_id()` |
| `#gpu_any_sync(mask, pred)` | `gpu::any_sync(mask, pred)` |
| `#gpu_transfer(val)` | `transfer_to_device(val)` / `transfer_to_host(val)` |
| `#[intrinsic("nvvm")]` | `unsafe` + `#[justify("…")]` |
| `#[relaxed(reason = "...")]` | `unsafe` + `#[justify("…")]` + `effects[nondet::race]` |
| `#[fire_and_forget]` | `detach(task)` |
| `class[linear] GpuScene` | `struct GpuScene` (все типы линейны) |
| `requires_sync = "block"` в атрибутах | удалено; только `config:` при launch |
| `shared_mem` в атрибутах + `config:` | только `config:` |
| `shared[Ray].alloc(256)` на хосте | `extern shared` в kernel + размер в `config:` |
| `#gpu_host_callback(...)` | удалён (нереализуем) |
| `gpu = ["cuda", "rocm"]` | мономорфизация; отдельные билды |
| `fun[non_deterministic(...)]` | `effects[nondet::race]` |
| `requires_capabilities` | `#cap` + манифест |
| «Safe GPU: no data races» по умолчанию | permission-типы + `#[relaxed(race)]` |
| «No divergent barriers» по умолчанию | uniformity-анализ (strict) или `#[relaxed(divergence)]` |
| «cubin» как прямой вывод LLVM | PTX → `ptxas` → cubin |
| SPIR-V для Vulkan и OpenCL | разделение: `spirv-compute` vs `spirv-graphics` |
| `GpuMemoryOrder` без scope | `GpuScope` + `GpuMemoryOrder` |
| Float atomics по умолчанию | запрещены; требуют `unsafe` + `#[justify]` |

---

## Приложение C. Открытые вопросы

- Верификация GPU-кернеров через VerCors/Viper (отдельный YUP).
- Модель памяти для multi-GPU (P2P, NVLink).
- Интеграция с тензорными ядрами (tensor core intrinsics).
- Оптимизация shared memory usage (bank conflicts).
- Динамический выбор backend на рантайме (runtime dispatch).
- Интероперабельность с другими GPU-языками (CUDA C++, HIP).
