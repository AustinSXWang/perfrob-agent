# Perf Skills 文档

> 本文档描述一套基于 Perfetto Trace 与 Android 日志的性能分析技能体系，目标是可复刻、可扩展、可维护。
> 原始内容来自图片转文字，已完成语句规整；本次拓展补充了总体架构、公共设计、逐技能的流程与边界、配置示例和验收清单。
> 标注为“示例”的内容为设计建议，落地时请按实际产品规格调整。

## 1. 文档说明与总体架构

### 1.1 目标与读者

- 目标：把启动/转场、滑动丢帧、线程阻塞、IO、内存等场景的根因定位能力，拆成职责单一、可组合复用的技能集合。
- 读者：负责复刻与维护的实现者、质量负责人。
- 使用方式：先读第 1~2 节理解总体设计与公共约定，再按第 10 节顺序逐层落地；每个技能条目给出能力、脚本、流程、输入输出、关键实现点与边界。

### 1.2 总体架构

分层：

- **common**：trace 服务管理、SQL 查询模板、统一结果模型、阈值与严重度。
- **discover**：CPU 架构、前台进程、启动/转场与丢帧时间片、日志锚点。
- **analyzers**：thread_state 及各状态专项（Running/Runnable/Sleeping/IO/Non-IO）、系统负载、内存。
- **orchestration**：boot-transition、scroll-frame-drop、batch、unified 等场景编排。
- **log_analysis**：日志预处理与 Android 日志专项。
- **reporting**：Markdown / 标准化 JSON / HTML / Excel 与聚类。

数据流：

```mermaid
flowchart LR
  A[setup-windows] --> B[trace-start]
  B --> C{编排入口}
  C -->|启动/转场| D[launch-analyze]
  C -->|滑动/丢帧| E[scroll-analyze]
  C -->|批量| F[batch-analyze]
  D --> G[发现与定位]
  E --> G
  F --> G
  G --> H[thread_state 阈值判定]
  H --> I[专项下钻: Running/Runnable/Sleeping/IO/Non-IO/负载/内存]
  I --> J[日志证据: align-logs + logs]
  J --> K[reporting: Markdown/JSON/HTML/Excel]
  K --> L[trace-stop]
```

### 1.3 通用约定

- **命名**：技能名用 kebab-case，脚本名用 snake_case，结果文件统一命名 `<analysis>-result.json`。
- **时间**：trace 内部统一使用原始时间戳；对外展示统一换算为毫秒/秒；日志时间单独维护映射，禁止混用。
- **错误**：查询失败、事件缺失、锚点无法匹配时，一律输出“不足以判定”并说明原因，禁止伪结论。
- **幂等**：初始化、清理、预处理均可重复执行；每次运行写入独立目录（建议 `run_<task_id>/`）。
- **动态字段**：标准化输出剔除 PID、TID、时间戳等动态字段，保留静态维度用于聚类。
- **证据回链**：所有结论必须能回链到 trace 区间、slice 或日志命中行。

## 2. 公共基础与配置规范

### 2.1 trace_service.py

职责：Trace Processor 生命周期管理。

- `init(trace_path, port=None, output_dir=None)`：检查端口、处理旧服务、启动进程、健康检查、持久化服务信息。
- `query(sql)`：执行 SQL 并返回结果，带超时与重试。
- `cleanup(service_info)`：按记录的 PID/端口终止进程并清理临时资源。
- 服务信息（ServiceInfo）：`pid`、`port`、`service_url`、`query_url`、`trace_path`、`started_at`。
- 关键点：健康检查必须使用真实 `/query` 请求而非仅端口连通；启动超时后自动回收半启动进程。

### 2.2 trace_queries.py

职责：SQL 模板集中管理，禁止在业务代码中散落 SQL。

- 模板分类：
  - thread_state：窗口内状态聚合、状态分布。
  - slices：launch slice、阻塞 slice、Running 窗口内函数/slice。
  - 调度：Runnable 等待、抢占事件、CPU 亲和性、RT/VIP 状态。
  - counter：CPU 频点、内存（MemAvailable / MemFree）。
  - frame：丢帧事件、SurfaceFlinger commit。
- 关键点：参数化查询；限制返回行数；查询次数上限；失败重试与超时。

### 2.3 models.py：统一结果模型

`standardized_analysis.json` 是单样本的统一产物，字段示意（示例）：

```json
{
  "schema_version": "1.0",
  "meta": {
    "task_id": "run_20260814_001",
    "trace_path": "/data/traces/app.pftrace",
    "device": "Pixel-Example",
    "app": "com.example.app",
    "window_start_us": 1234567890,
    "window_end_us": 1234569000,
    "cpu_topology": "1 大核 + 3 中核 + 4 小核"
  },
  "anomalies": [
    {
      "id": "anom-001",
      "dimension": "runnable",
      "severity": "high",
      "actual": 0.62,
      "threshold": 0.3,
      "ratio": 2.07,
      "reason": "目标线程频繁 Runnable 等待，抢占源为 RT 线程",
      "evidence_refs": ["evidence-001"],
      "conclusion": "被高优线程抢占导致调度延迟"
    }
  ],
  "evidence": [
    {
      "id": "evidence-001",
      "source": "runnable_detail",
      "type": "event_list",
      "link": "trace://...",
      "rows": 12
    }
  ],
  "summary": {
    "window_duration_ms": 1110,
    "state_ratio": {
      "running": 0.31,
      "runnable": 0.62,
      "sleeping": 0.05,
      "io": 0.01,
      "non_io": 0.01
    }
  }
}
```

用于聚类/汇总的标准化版本剔除动态字段：PID、TID、精确时间戳、trace 绝对路径。

### 2.4 thresholds.py 与 Product_Spec_And_Standard.json

- 所有阈值外置，运行时不硬编码；报告中回显“实际值、阈值、严重度、数据来源”。
- 严重度口径：`severity = 实际值 / 阈值` 的超出比例，按 high/medium/low 排序。
- 配置示例（数值仅为占位，按实际产品规格填写）：

```json
{
  "schema_version": "1.0",
  "device": "default",
  "severity_ratio": {"high": 2.0, "medium": 1.5, "low": 1.2},
  "state_ratio": {
    "running": {"low": 0.2, "medium": 0.4, "high": 0.6},
    "runnable": {"low": 0.1, "medium": 0.2, "high": 0.35},
    "sleeping": {"low": 0.4, "medium": 0.6, "high": 0.8},
    "io": {"low": 0.05, "medium": 0.1, "high": 0.2},
    "non_io": {"low": 0.05, "medium": 0.1, "high": 0.2}
  },
  "runnable": {"wait_threshold_ms": 50, "max_queries_per_event": 8},
  "frame_drop": {"long_frame_ms": 200},
  "io": {"top_n": 10, "long_io_ms": 100},
  "log": {"before_minutes": 5, "after_minutes": 5}
}
```

## 3. 环境准备

### setup-windows

- 能力：初始化 Windows uv 与 Python 依赖环境。
- 触发场景：首次部署、CI 构建、依赖变更后。
- 脚本：`scripts/prepare_uv_env.py` 负责 Windows uv/Python 环境诊断；首次部署统一从根目录 `setup_windows.cmd` 开始。
- 工作流程：
  1. 检查 uv 是否存在，缺失则安装。
  2. 检查锁文件与环境一致性。
  3. 执行 `uv sync` 安装依赖。
  4. 输出环境诊断信息（uv 版本、Python 版本、依赖数量、关键包可用性）。
- 关键实现点：
  - 幂等：重复执行不重复下载、不报错。
  - 诊断明确：失败时指出是 uv 缺失、网络问题还是依赖冲突。
- 复刻重点：实现幂等的依赖安装与明确的环境诊断信息。

## 4. Trace 服务管理

### trace-start

- 能力：加载 trace 并启动 Perfetto Trace Processor HTTP 服务，为后续模块提供 SQL 查询接口。
- 触发场景：任何需要执行 SQL 查询的技能运行前。
- 脚本：`scripts/init_trace_processor.py`
  - 检查端口可用性和占用进程。
  - 发现旧服务时调用清理逻辑，或终止长期占用端口的进程。
  - 启动 Trace Processor，轮询 `/query` 验证服务就绪。
  - 在输出目录保存服务信息（PID、端口、服务 URL、trace 路径）。
- 工作流程：
  1. 确定端口（显式指定或自动分配）。
  2. 端口占用检查与旧服务处理。
  3. 启动 Trace Processor 服务进程。
  4. 轮询 `/query` 直到就绪（带超时）。
  5. 写入服务信息文件并返回。
- 输入：trace 文件路径；可选端口、输出目录。
- 输出：service_url、query_url、PID、port、trace 路径。
- 关键实现点：
  - 超时阈值可配置，超时后自动清理半启动进程。
  - 就绪校验用真实查询而非仅端口连通。
  - 服务信息持久化，供 cleanup 使用。
- 复刻重点：端口冲突、启动超时、健康检查、服务元数据持久化必须保留。

### trace-stop

- 能力：关闭当前任务启动的 Trace Processor，并清理服务元信息与临时资源。
- 触发场景：分析结束、异常退出、超时回收。
- 脚本：`scripts/cleanup_trace_processor.py`
  - 读取服务信息文件。
  - 检查 PID 是否仍存在，并终止该进程。
  - 删除状态文件及相关临时输出；无服务时保持幂等成功。
- 工作流程：
  1. 读取服务信息；文件不存在则视为已清理，直接成功返回。
  2. 校验 PID 与记录的端口/URL 匹配后再终止，防止误杀。
  3. 删除状态文件与临时目录。
  4. 输出清理结果。
- 输入：`--output_dir`
- 关键实现点：只按任务记录的 PID/端口清理，不按进程名匹配；终止后确认进程退出。
- 复刻重点：只能根据任务记录的 PID/端口清理，避免按进程名误杀。

### log-prep

- 能力：预处理分散的 Android 日志，目前实现 bigdata 合并策略。
- 触发场景：多机/多目录收集的原始日志、压缩包。
- 脚本：`scripts/preprocess_logs.py`
  - 解压 ZIP、TAR、GZ、BZ2、XZ 等压缩文件。
  - 递归发现以 `applogcat-log` 开头或包含 `_adb_logcat_` 的日志文件。
  - 去重、按文件名排序、容错读取，合并为统一日志文件。
- 工作流程：
  1. 遍历输入目录，解压支持的压缩格式。
  2. 按规则发现日志文件，记录命中/失败统计。
  3. 容错读取（跳过损坏文件并记录），按文件名排序。
  4. 去重合并，输出统一日志文件与统计信息。
- 输入：`--log_path`、`--output_dir`，可选 `--log_strategy`
- 输出：统一日志文件、文件发现/失败统计（供报告与排查）。
- 关键实现点：发现规则与解压策略配置化；大文件流式处理，避免内存峰值。
- 复刻重点：把日志发现规则和压缩格式支持做成可配置策略，并输出文件发现/失败统计。

## 5. 总入口与报告编排

### launch-analyze

- 能力：启动、冷/热启动、页面转场、启动卡顿等场景的总入口。
- 触发场景：用户提供 trace 并声明场景为启动/转场/启动卡顿。
- 脚本：无；主要是编排规则。
- 流程：环境准备 → 服务初始化 → CPU 架构 → 前台进程 → 启动/转场时间范围 → 线程状态阈值判定 → Running/Runnable/Sleeping/IO/Non-IO 下钻 → 系统负载/内存/日志证据 → 报告 → 清理。
- 阈值规则：从外部 `Product_Spec_And_Standard.json` 读取 Running、Runnable、Sleeping、IO、Non-IO 阈值；不应硬编码。
- 工作流程：
  1. 环境准备与服务初始化。
  2. 识别 CPU 架构与前台进程（未指定时）。
  3. 通过 find-launch 确定时间范围。
  4. thread_state 聚合 + 阈值判定，得到异常状态集合。
  5. 对每个异常状态并行下钻（Running/Runnable/Sleeping/IO/Non-IO）。
  6. 补充系统负载、内存与日志证据。
  7. 生成报告并清理服务。
- 关键实现点：
  - 判定与下钻分离：先出异常清单，再逐项深挖。
  - 多个异常状态可同时下钻，结果按严重度合并。
  - 单分支失败不影响主流程，失败原因进入报告。
- 复刻重点：严重度 = 相对阈值的超出比例，按 high/medium/low 排序；多个异常状态可同时下钻。

### scroll-analyze

- 能力：滑动卡顿、滑动丢帧、滑动反应慢等场景的总入口。
- 触发场景：滑动相关 trace。
- 脚本：无；依赖同一套分析能力。
- 区别：时间片由 find-jank 提供，而非 find-launch。
- 工作流程：与 boot 入口一致，仅将时间片发现替换为丢帧事件；丢帧区间内的线程状态与阻塞下钻复用同一套工作流。
- 关键实现点：将“时间片发现”抽象为接口，boot 与 scroll 入口共用根因工作流，新增场景只需提供新的时间片实现。
- 复刻重点：将“时间片发现”抽象为接口，以便不同业务场景复用同一根因工作流。

### report

- 能力：把子技能产物渲染成 HTML 性能报告，采用分步骤写入避免大文件失败。
- 脚本：无独立脚本。
- 报告要求：基础信息、问题表象、异常维度、根因和证据、阻塞链、结论、优化建议；只展示异常，不展示正常项。
- 工作流程：
  1. 收集各子技能的结构化结果。
  2. 构造结构化中间模型。
  3. 生成 Markdown、标准化 JSON、HTML。
  4. 分步骤/分块写入 HTML，避免单次大写入失败。
- 关键实现点：
  - 标准化 JSON 剔除 PID/TID/时间等动态字段。
  - 每条结论带证据回链（trace 区间、slice、日志行）。
- 复刻重点：先构造结构化中间模型，再生成 Markdown、标准化 JSON 和 HTML；标准化 JSON 要剔除 PID/TID/时间等动态字段。

### batch-analyze

- 能力：批量分析启动、转场、滑动丢帧类 trace。
- 触发场景：回归测试、版本对比、多设备/多用例批量分析。
- 脚本：
  - `scripts/batch_analyze.py`：识别单个 trace 或目录内的 `.pftrace`、`.ftrace`、`.perfetto`，逐个调用统一分析，汇总结果、生成 Excel 和批次摘要。
  - `scripts/unified_analyze.py`：单 trace 统一编排器；加载产品规范、判定异常、调用 Running/Runnable/Sleeping/IO/Non-IO 分析，并包含可选 LLM 报告调用入口。
- 工作流程：
  1. 扫描输入，构建样本清单。
  2. 每个样本独立调用 unified_analyze。
  3. 汇总标准化结果，生成 Excel 与批次摘要。
  4. 保留每个样本的失败原因。
- 关键实现点：
  - 单样本失败隔离，单个失败不影响其他样本。
  - 批次并发需控制并发数，避免资源耗尽。
  - 输出按样本分目录，避免文件覆盖。
- 复刻重点：单样本分析与批次调度分离；每个样本独立输出，单个失败不影响其他样本，汇总应保留失败原因。

### cluster-results

- 能力：对多个 `standardized_analysis.json` 做跨样本聚类、统计与 HTML 可视化。
- 触发场景：多批次结果对比、问题收敛度评估、Top 问题排序。
- 脚本：`scripts/cluster_analysis.py`
  - 递归加载标准化结果。
  - 规范化时长、百分比、内存、IO 指标。
  - 按根因类型、根因指标、应用、设备聚类。
  - 生成总体摘要、控制台统计和 Chart.js HTML 报告。
- 工作流程：
  1. 递归收集样本 JSON。
  2. 单位与口径规范化（ms/s、MB/GB、百分比）。
  3. 多维聚类并统计分布。
  4. 输出控制台摘要与 Chart.js 报告。
- 关键实现点：指标规范化规则集中维护；聚类结果保留样本回链，可追溯到原始分析文件。
- 复刻重点：聚类口径一致、样本可回溯。

## 6. 发现与定位

### cpu-topology

- 能力：从 trace fingerprint 获取产品编码，再通过芯片知识库识别大/中/小核和频点。
- 触发场景：任何需要 CPU 拓扑上下文的专项分析前。
- 脚本：`scripts/get_cpu_architecture.py`
  - 查询 Android build fingerprint。
  - 解析产品码。
  - 读取 `references/chip_platform_knowledge_base.md`。
  - 输出 CPU 编号、核心类型与频点描述。
- 工作流程：
  1. 从 trace 元数据查询 build fingerprint。
  2. 解析产品码，查芯片知识库。
  3. 匹配大/中/小核拓扑与频点表。
  4. 输出映射结果；未知设备降级并保留原始 fingerprint。
- 关键实现点：知识库带版本与来源字段；未知型号标记为降级，不影响后续分析。
- 复刻重点：构建“fingerprint → 产品码 → CPU 拓扑”的可扩展知识库；未知设备必须降级且保留原始 fingerprint。

### find-process

- 能力：在用户未指定应用时发现前台进程。
- 触发场景：trace 未附带应用参数时自动识别目标。
- 脚本：`scripts/find_foreground_process.py`：查询 Trace Processor 并输出前台进程列表及数量。
- 工作流程：
  1. 用户已明确指定进程则跳过。
  2. 通过前台 Activity/进程相关 slice 查询候选进程。
  3. 按配置的选择策略输出最终进程及候选列表。
- 关键实现点：多候选进程按置信度排序，选择策略配置化；候选列表留档供确认。
- 复刻重点：用户明确指定进程时跳过；多候选进程的选择策略应配置化。

### find-launch

- 能力：通过 `launching:process_name` Slice 定位启动或转场的起止时间。
- 触发场景：启动/转场分析的时间窗口发现。
- 脚本：`scripts/find_launch_range.py`：按 process_name 查询 launch slice。
- 工作流程：
  1. 查询目标进程的 launching slice。
  2. 解析启动/转场阶段起止点。
  3. 返回候选区间及选择依据。
- 关键实现点：同一进程多次启动时返回全部候选并给出排序依据；无 slice 时降级为 SurfaceFlinger/Activity 记录，仍无法匹配则输出“不足以判定”。
- 复刻重点：建议返回所有候选区间和选择依据，而不是只返回一个。

### find-jank

- 能力：定位每个 PID + thread_name + TID 组合最严重的一段丢帧。
- 触发场景：滑动/渲染卡顿分析的时间窗口发现。
- 脚本：`scripts/find_frame_drop.py`
  - 查找丢帧事件。
  - 按线程组合归类。
  - 提取最大丢帧的开始、结束和持续时间。
- 工作流程：
  1. 从 frame timeline 事件提取丢帧。
  2. 按 PID + thread_name + TID 分组。
  3. 每组取最大丢帧，并保留原始丢帧列表。
- 关键实现点：原始列表与最大值同时输出，避免频繁小卡顿被单次最大值掩盖。
- 复刻重点：同时保留原始丢帧列表和最大值，避免丢失频繁小卡顿信息。

### align-logs

- 能力：将 trace 时间片映射为可用于日志分析的时间字符串。
- 触发场景：需要把 trace 结论与 Android 日志交叉验证时。
- 脚本：`scripts/find_log_start_end.py`
  - 查询 SurfaceFlinger commit 记录。
  - 查找最接近开始/结束时间的 commit。
  - 提取日志时间并保存映射结果。
- 工作流程：
  1. 查询 SurfaceFlinger commit 序列。
  2. 分别匹配最接近时间片起止的 commit。
  3. 取 commit 对应日志时间，保存映射结果。
- 关键实现点：显式处理 trace 与 log 时间基准不一致；无匹配锚点时输出“不足以判定”并说明原因。
- 复刻重点：需要显式处理 trace 和 log 时间基准不一致，以及无法匹配锚点的情况。

## 7. 线程状态、CPU 与调度分析

### thread-state

- 能力：统计指定线程在时间范围内的状态分布，是专项分析的分流器。
- 触发场景：任何专项分析的入口步骤。
- 脚本：`scripts/analyze_thread_state.py`
  - 查询 thread_state。
  - 汇总 Running、Runnable、Sleeping、IO（D 状态）、Non-IO 等时长和占比。
- 输入：`--pid`、`--thread_name`、`--tid`、`--start_time`、`--end_time`、`--url`、`--output_dir`
- 输出：状态分布 JSON（窗口时长、原始状态、归并状态、占比）。
- 工作流程：
  1. 查询窗口内该线程的 thread_state 事件。
  2. 按归并口径聚合时长与占比。
  3. 与阈值比对，输出异常状态清单。
- 关键实现点：统一状态归并和百分比口径（分母 = 窗口时长）；D 状态归 IO、其余阻塞归 Sleeping/Non-IO 的规则集中维护。
- 复刻重点：统一状态归并和百分比口径；结果需包含窗口时长、原始状态、归并状态和占比。

### running

- 能力：对 Running 状态深入分析，覆盖大核占比、CPU 频点、编译优化、JIT 耗时、热点函数。
- 触发场景：线程 Running 占比异常或需要解释性能瓶颈来源时。
- 脚本：
  - `scripts/analyze_thread_big_core_ratio.py`：根据 CPU 拓扑和调度事件，计算目标线程大核运行占比。
  - `scripts/analyze_cpu_frequency.py`：统计窗口内各 CPU/核心簇频点和平均值。
  - `scripts/analyze_compile_level.py`：分析进程/线程的编译优化级别。
  - `scripts/analyze_jit_thread_duration.py`：定位 JIT 线程并统计其 Running 耗时。
  - `scripts/analyze_running_functions.py`：提取 Running 窗口内的耗时函数或 slice。
- 工作流程：
  1. 计算目标线程大核运行占比。
  2. 统计窗口内各 CPU/核心簇频点与平均值。
  3. 分析编译优化级别与 JIT 线程耗时。
  4. 提取 Running 窗口内耗时函数/slice。
- 关键实现点：每个维度输出独立证据，编排层再合并结论；CPU 拓扑作为共享上下文传入。
- 复刻重点：每个维度输出独立证据，编排层再合并结论；CPU 拓扑作为共享上下文传入。

### runnable

- 能力：分析线程处于 Runnable 但未及时获得 CPU 的调度等待，并按决策树定位原因。
- 触发场景：thread_state 显示 Runnable 占比超阈值时。
- 脚本：`scripts/analyze_runnable_detail.py`
  - 找到目标线程的 Runnable 事件，并筛选超过阈值的等待。
  - 分析 RT/VIP 标签、lock_list、系统/Top 线程负载、CPU 亲和性、CPU 架构和频点。
  - 查询事件前状态、下次运行 CPU、连续运行时间、抢占线程类型与 RT/VIP 状态。
  - 汇总所有异常到事件级列表。
- 工作流程：
  1. 候选事件提取。
  2. 逐事件特征查询。
  3. 决策树规则判定。
  4. 证据聚合输出。
- 关键实现点：拆为候选事件提取、特征查询、规则判定、证据聚合四层；限制每事件查询次数，避免大量 HTTP SQL 往返。
- 复刻重点：拆为候选事件提取、特征查询、规则判定、证据聚合四层；限制每事件查询次数，避免大量 HTTP SQL 往返。

### system-load

- 能力：分析系统整体负载，并在高负载时追踪 Top 进程和线程。
- 触发场景：目标线程调度延迟疑似系统繁忙导致时。
- 脚本：
  - `scripts/analyze_system_load.py`：计算窗口内系统 CPU 负载。
  - `scripts/analyze_detailed_load.py`：输出进程和线程维度 Top N 负载。
- 工作流程：
  1. 计算窗口内系统 CPU 负载曲线。
  2. 高负载时取进程/线程 Top N。
  3. 与目标线程分析结果交叉定位竞争来源。
- 关键实现点：两层使用相同 CPU 时间口径；CPU 核数自动推断或可配置。
- 复刻重点：两层使用相同 CPU 时间口径；CPU 核数应自动推断或可配置。

### memory

- 能力：分析窗口内系统内存状态。
- 触发场景：怀疑内存压力导致进程被杀或性能劣化时。
- 脚本：`scripts/get_memory_info.py`：读取 MemAvailable、MemFree 等 trace counter，汇总并保存兼容产物 `analyze-memory_result.json`。
- 工作流程：
  1. 查询内存相关 counter。
  2. 汇总趋势、窗口极值。
  3. 结合阈值判定内存压力；counter 缺失时输出数据不可用。
- 关键实现点：counter 缺失不等于内存正常，必须报告数据不可用；低内存判定需结合证据，不单独下结论。
- 复刻重点：counter 缺失时要报告数据不可用，不能把缺失当作内存正常。

## 8. Sleeping、IO、Non-IO 阻塞分析

### sleeping

- 能力：找出最长 Sleeping 阻塞并递归追踪唤醒链，对关键线程继续做状态专项根因分析。
- 触发场景：线程长时间 Sleeping，需要解释阻塞与唤醒来源时。
- 脚本：
  - `scripts/analyze_sleeping_blocking.py`：获取阻塞 slice，筛选 Top 5 Sleeping，递归分析阻塞/唤醒关系。
  - `scripts/analyze_top_processes_parallel.py`：读取 Sleeping 结果，按关键进程/线程的状态分布调用 Running、Runnable、IO、Non-IO 分析并汇总。
- 工作流程：
  1. 获取阻塞 slice，取 Top 5 Sleeping。
  2. 递归追踪阻塞/唤醒链。
  3. 对关键线程运行状态分布专项。
  4. 汇总唤醒链结论。
- 关键实现点：循环检测、最大递归深度、跨进程噪声过滤、链路截断说明。
- 复刻重点：必须有循环检测、最大递归深度、跨进程噪声过滤和链路截断说明。

### io

- 能力：诊断指定线程和时间片内的 IO 耗时、预读、长 IO、文件系统读页与重复 LBA。
- 触发场景：线程处于 IO 等待（D 状态）或文件读写耗时明显时。
- 脚本：
  - `scripts/get_io_info.py`：统计目标线程 IO 总时长、次数、进程/线程信息。
  - `scripts/get_preread_io_info.py`：统计预读线程 IO，判断预读是否有效。
  - `scripts/get_max_io_dur_limit10.py`：找出最长的 10 笔 IO 事件。
  - `scripts/trace_splitter.py`：按时间片裁剪 text 或 Perfetto trace。
  - `scripts/erofs_readpage_analyzer.py`：解析 EROFS 读页事件，按 inode/文件节点统计次数与读取量。
  - `scripts/f2fs_readpage_analyzer.py`：解析 F2FS 读页事件，职责与 EROFS 脚本同构。
  - `scripts/repeated_lba_analyzer.py`：统计逻辑块地址重复读取。
  - `trace_to_text`：外部 trace 二进制转文本工具，供文件系统和 LBA 解析使用。
- 工作流程：
  1. SQL 路径：线程态总体 IO 时长/次数统计。
  2. 预读有效性判断。
  3. 最长的 10 笔 IO 事件定位。
  4. 文本路径：trace 转文本，解析 EROFS/F2FS 读页与重复 LBA。
- 关键实现点：
  - 保留两条路径：SQL 的线程态总体 IO 分析 + 文本 ftrace 的文件/页/块级解析。
  - 单次结果按任务 ID 分文件，而非多脚本追加同一文件。
  - 大 trace 转文本后按时间片裁剪，控制解析范围。
- 复刻重点：保留两条路径：SQL 的线程态总体 IO 分析，以及文本 ftrace 的文件/页/块级解析；单次结果建议按任务 ID 分文件，而非多脚本追加同一文件。

### blocking

- 能力：分析非 IO 阻塞的时长、函数和阻塞原因。
- 触发场景：线程阻塞但非 IO 导致（锁、Binder/IPC、调度等待等）。
- 脚本：
  - `scripts/get_non_io_info.py`：汇总 Non-IO 阻塞时长与次数。
  - `scripts/get_non_io_blocked_function_info.py`：查找阻塞期间的函数/slice。
  - `scripts/get_non_io_blocked_reason.py`：关联阻塞事件、runnable 信息和唤醒者状态，按线程/状态统计原因。
  - `scripts/get_non_io_blocked_reason_single.py`：重点分析单笔超过 100ms 的长阻塞。
- 工作流程：
  1. 汇总 Non-IO 阻塞时长与次数。
  2. 查找阻塞期间函数/slice。
  3. 关联唤醒者信息，按线程/状态统计原因。
  4. 单笔超过 100ms 的长阻塞单独深挖。
- 关键实现点：归因输出区分锁、Binder/IPC、调度等待、未知唤醒源，并给出置信度；明确 Non-IO 状态定义。
- 复刻重点：明确 Non-IO 状态定义；归因输出要区分锁、Binder/IPC、调度等待和未知唤醒源，并给出置信度。

## 9. Android 日志专项

### logs

- 能力：分析 Android 日志中的查杀、冻结/解冻、关联拉起；支持全量日志或问题时间片前后窗口。
- 触发场景：需要从日志侧验证进程被杀、后台冻结或组件拉起链时。
- 脚本：`scripts/analyze_log.py`
  - 解析日志时间并计算分析窗口。
  - 运行查杀、冻结/解冻、关联拉起分析器。
  - 统计 Top 进程。
- 输出：兼容产物 `analyze-log.txt` 明细与 `analyze-log-conclusion.json` 结论。
- 输入：`--output_dir`，可选 `--log_file`、`--start_time`、`--end_time`、`--before_minutes`、`--after_minutes`
- 工作流程：
  1. 解析日志时间，计算分析窗口（全量或问题时间片前后窗口）。
  2. 运行查杀、冻结/解冻、关联拉起三类分析器。
  3. 统计 Top 进程。
  4. 输出明细与结论，结论回链原始日志命中行。
- 关键实现点：正则/关键字规则可按 Android/ROM 版本扩展；结论必须回链到原始日志命中。
- 复刻重点：正则/关键字规则应可按 Android/ROM 版本扩展，结论要能回链到原始日志命中。

## 10. 推荐复刻顺序

1. 基础版：Trace 服务管理、目标进程发现、启动范围/丢帧发现、线程状态统计。
   - 验收：单 trace 能输出时间范围与线程状态分布。
2. 核心版：Running、Runnable、IO、Non-IO、系统负载分析和阈值编排。
   - 验收：能输出带阈值、严重度与证据的根因结论。
3. 深度版：Sleeping 唤醒链、文件系统读页/LBA、内存和日志时间对齐。
   - 验收：唤醒链、IO 解析、日志对齐结果可复现。
4. 规模化版：统一分析器、批处理、标准化 JSON、聚类、Excel/HTML 报告。
   - 验收：批处理容错、报告与聚类产物完整可用。

## 11. 建议的复刻目录

```text
skills/
  common/
    trace_service.py          # 启动、查询、健康、清理
    trace_queries.py          # SQL 模板与查询定义
    models.py                 # 统一结果 schema
    thresholds.py             # 外置阈值和严重度
    time_utils.py             # 时间基准与单位换算
  discover/
    get_cpu_architecture.py   # fingerprint -> 产品码 -> CPU 拓扑
    find_foreground_process.py
    find_launch_range.py
    find_frame_drop.py
    find_log_start_end.py
  analyzers/
    analyze_thread_state.py
    analyze_running/          # 大核占比/频点/编译/JIT/热点函数
    analyze_runnable_detail.py
    analyze_sleeping_blocking.py
    analyze_io/               # 线程态 IO/预读/读页/LBA
    analyze_non_io/
    analyze_system_load.py
    analyze_detailed_load.py
    get_memory_info.py
  orchestration/
    boot_transition_analyze_center.py
    scroll_frame_drop_analyze_center.py
    unified_analyze.py
    batch_analyze.py
  log_analysis/
    preprocess_logs.py
    analyze_log.py
  reporting/
    generate_html_report.py
    cluster_analysis.py
    excel_export.py
  references/
    chip_platform_knowledge_base.md
  scripts/
    init_trace_processor.py
    cleanup_trace_processor.py
  configs/
    product_spec_and_standard.json
```

## 12. 复刻风险与改进建议

原始风险清单：

- 多个脚本追加同名结果文件时容易并发覆盖；建议每次运行使用任务 ID 的独立目录，再由编排器汇总。
- CPU 拓扑知识库应带版本、来源、未知型号回退逻辑。
- 所有阈值与规则外置，并在报告中回显“实际值、阈值、严重度、数据来源”。
- Trace 查询失败、事件缺失、日志时间无法对齐时，必须输出“不足以判定”，避免伪结论。
- 若保留 LLM 报告生成，仅让其消费受控的结构化证据，不把 SQL 查询与阈值判定交给模型。

补充建议：

- 大 trace 分析注意内存与查询耗时：控制返回行数、按时间片裁剪、限制查询次数。
- 批处理并发应限制线程数，避免同时拉起多个 Trace Processor 耗尽资源。
- 报告体积：HTML 分步骤写入，图片/内联数据按需懒加载。
- 建立 golden trace 测试集，固化阈值口径与回归基线，防止改动破坏既有结论。
- 输出目录统一纳入清理策略，避免长期运行残留服务信息与临时文件。

## 13. 质量验收清单

功能验收：

- [ ] 初始化/清理可重复执行，且幂等成功。
- [ ] 端口冲突、启动超时、服务异常均有明确诊断信息。
- [ ] 所有“不足以判定”分支有原因说明，不产生伪结论。
- [ ] 报告结论可回链到 trace 区间、slice 或日志命中行。

数据验收：

- [ ] 状态归并与百分比口径统一，结果含窗口时长、原始状态、归并状态与占比。
- [ ] 标准化 JSON 已剔除 PID、TID、时间戳等动态字段。
- [ ] 报告中回显实际值、阈值、严重度与数据来源。

性能验收：

- [ ] 单事件查询次数有上限，批处理单样本失败不影响其他样本。
- [ ] 大日志/大 trace 使用流式或裁剪处理，无不可控内存峰值。
- [ ] 并发写文件按任务 ID 隔离，无同名覆盖。

测试建议：

- 用固定 golden trace 建立回归基线（时间范围、状态占比、严重度）。
- 为端口冲突、trace 损坏、counter 缺失、日志锚点缺失等异常路径准备最小用例。
- 批处理至少覆盖“单样本失败”与“全部成功”两条路径。

## 14. 术语表

| 术语 | 含义 |
| --- | --- |
| trace | Perfetto 采集的性能追踪文件，如 `.pftrace`、`.ftrace`、`.perfetto` |
| Trace Processor | Perfetto 提供的 SQL 查询服务，本文档通过 HTTP `/query` 使用 |
| slice | trace 中的时间段事件（如 launch、阻塞、函数执行） |
| counter | trace 中的数值型指标（如 CPU 频点、MemAvailable） |
| thread_state | 线程状态事件表，包含 Running、Runnable、Sleeping、IO、Non-IO 等 |
| Running | 线程正在 CPU 上执行 |
| Runnable | 线程就绪但尚未获得 CPU（调度等待） |
| Sleeping | 线程可中断睡眠（等待唤醒） |
| IO | 不可中断睡眠/IO 等待（D 状态） |
| Non-IO | 非 IO 原因阻塞（锁、Binder/IPC、调度等待等） |
| 大/中/小核 | 按芯片拓扑划分的 CPU 核心类型，对应不同频率与功耗 |
| fingerprint | Android build fingerprint，用于识别设备/产品编码 |
| EROFS / F2FS | Android 常见文件系统，读页事件可定位文件级 IO |
| LBA | Logical Block Address，逻辑块地址；重复读取说明存在无效 IO |
| 预读 | readahead，提前读入数据；预读无效表示命中率低 |
| SurfaceFlinger commit | 帧合成提交事件，用于对齐 trace 与日志时间 |
| 冷/热启动 | 冷启动为进程未存活时启动，热启动为进程存活时启动 |
| 转场 | 页面切换/过渡 |
| 丢帧 | 帧未在预期时间内完成渲染 |
| 阻塞链/唤醒链 | 由等待-唤醒关系串起的阻塞因果链路 |
| 标准化 JSON | 剔除动态字段、口径统一的 `standardized_analysis.json` |
