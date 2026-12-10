[English](README.md) | **中文** | [Français](README.fr.md)

# Codes-FR：法国现行法典静态分析与形式化验证系统

[![Codes-FR Verification CI](https://github.com/lulgabc/codes-fr/actions/workflows/ci.yml/badge.svg)](https://github.com/lulgabc/codes-fr/actions/workflows/ci.yml)
![Lean 4.35.0](https://img.shields.io/badge/Lean-4.35.0-blue)
![License MIT](https://img.shields.io/badge/License-MIT-green)

**Codes-FR** 是一套确定性、零信任（zero-trust）的计算法学工程系统，针对 **DILA LEGI 法国官方开源法律数据库**（时间快照锁定在 **`T0 = 2026-11-08`**，覆盖全部 **`77` 部现行有效文本、`165,470` 条有效法条、`1,050,212` 条 XML 引用边**）开展全语料引用与结构静态审计，并结合 **Lean 4.35.0** 形式化定理证明、**SWI-Prolog** 约束逻辑编程以及面向 **Publicodes（`@socialgouv/modeles-social`）** 的 **15,000 组**三引擎差分验证。

> [!NOTE]
> 本项目对每项发现都显式标注知识层级（`KERNEL_VERIFIED_LEAN4`、`DETERMINISTIC_DATALOG`、`DIFFERENTIAL_ORACLE`、`AUTOMATED_SILVER` 或 `not_yet_automated`），绝不将启发式估计混同于数学证明。本仓库为软件与学术研究工具，不构成法律意见。

---

## 1. 项目构成与整体架构

不同于仅做 RAG 检索或玩具级规则示例的法律项目，**Codes-FR** 由从官方原始归档直达 AI/Web 接口的四层协同架构组成：

```mermaid
flowchart LR
  LEGI["DILA LEGI 官方快照 T0 2026-11-08 (77 部文本 / 165,470 条有效法条)"] --> DB["DuckDB 只读快照 (snapshot.duckdb)"]
  DB --> WSA["1. Workspace A: fr-law-linker (Souffle Datalog + F1/F2 抽取 + 法案 CI)"]
  DB --> CORPUS["2. 全法典 Lean 4 库: fr-law-corpus (77 分片 + Cite + Bill + Mutation)"]
  DB --> WSB["3. Workspace B: fr-law-semantics (Prolog + Lean 4 QRat + Publicodes)"]
  WSA --> CAT["目录汇总与零信任审计 (build_catalogs.py + audit_all.sh)"]
  CORPUS --> CAT
  WSB --> CAT
  CAT --> UI["4a. 本地 Web 看板与 REST API (dashboard/)"]
  CAT --> MCP["4b. 零依赖 stdio MCP 服务 (mcp_server.py)"]
```

### 核心模块逐一拆解

| 模块 / 目录 | 在项目中的职责 | 核心引擎与技术栈 | 已验证范围与关键产出 |
| --- | --- | --- | --- |
| **1. [`fr-law-linker/`](fr-law-linker/README.md)** *(Workspace A — 语料 ETL、Datalog 宏审计与立法 CI)* | 将 1.26 GB 官方 DILA LEGI 压缩包清洗入库至规范化 SQLite/DuckDB `T0` 快照；执行全法典静态结构审计；抽取 XML 未标注的纯文本引文（`F1`/`F2`）；对在审法案（参议院 *PJL 26-192*）进行条文级“持续集成（CI）”体检。 | DuckDB、SQLite、**Soufflé Datalog**、Python 3.12 (`uv`)、三轮自动化银标抽检 (`AUTOMATED_SILVER`) | `1.047 s` 审计完 `77` 部文本与 `1,050,212` 条 XML 引用；`~0.5 s` 完成 `426` 条款法案 `L1`/`L2`/`L3` 影响范围分析。 |
| **2. [`fr-law-corpus/`](fr-law-corpus/README.md)** *(全 77 部法典的可导入 Lean 4 结构库)* | 由 [`generate_corpus.py`](fr-law-linker/lean_gen/generate_corpus.py) 确定性编译全部 `77` 部文本（`76` 部法典 + 1958 年宪法）为分片模块 `FrLawCorpus.Gen.C01..C77_*`（单文件均 `< 3 MB`），在 Lean 内核校验引用闭环、法定定义单法典作用域、原文防漂移、模拟修法检查与内核变异测试。 | **Lean 4.35.0**（零 Mathlib）、$O(\log N)$ 平衡二叉树 `NatTree`、Base-256 GMP 大整数编码 `EncodedText`、`by decide` / `by decide +kernel` | 与 Soufflé 达到 **100.00% 比特级一致**（`45,013` 悬空、`4,287` 已废止引用、`1,185` 外部缺失、`132` 定义越界）；`10` 项 `Says` 原文证明；`41` 组变异测试 `0` 幸存。 |
| **3. [`fr-law-semantics/`](fr-law-semantics/README.md)** *(Workspace B — 可执行法律语义与全称定理证明)* | 针对《法国劳动法典》（*Code du travail*）两个核心计算切片——法定解雇补偿金（`L. 1234-9` / `R. 1234-1..4`）与工伤不适任双重补偿及预告期（`L. 1226-14` / `L. 1234-1` / `L. 1234-5`）——进行逐句原文锚定、多引擎形式化建模与全称量词定理证明。 | **SWI-Prolog** (`s(CASP)` + `CLP(Q)`)、**Lean 4** (`QRat` 精确有理数 + Catala 风格 `DefaultLogic`)、**Node.js** (`@socialgouv/modeles-social` Publicodes) | 证明 **`14 / 14`** 条全称定理（仅依赖 `[propext, Quot.sound]`）；Prolog 与 Lean 4 在 **`15,000 / 15,000`** 向量上 `0` 漂移；相对 Publicodes `0` 个逻辑错误（`MODEL_BUG = 0`）。 |
| **4a. [`dashboard/`](dashboard/) 与 [GitHub Pages 在线版](https://lulgabc.github.io/codes-fr/)** *(交互式 Web 看板、Three.js 3D 星图与 REST API)* | 通过 [`build_data.py`](dashboard/build_data.py) 预聚合审计结果至 [`data.json`](dashboard/static/data.json)，由 [`server.py`](dashboard/server.py) 与 [`atlas3d.js`](dashboard/static/atlas3d.js) 驱动零外部 CDN 的交互界面，并通过 [`build_pages.py`](scripts/build_pages.py) 自动打包为免后端 **GitHub Pages** 静态站点。 | Python HTTP 服务 (`127.0.0.1:8765`)、本地打包 **Three.js r187**（77 法典星系与 3D 定理数学曲面）、静态模式 BigInt 精确求值器 | 提供 `GET /api/codes`、`/api/search`、`/api/taxonomy`、`/api/theorems`、`/api/article/:id`、`POST /api/lint-bill`、三引擎实时测算与 **3D Atlas** 标签页。 |
| **4b. [`mcp_server.py`](mcp_server.py) 与 [`MCP.md`](MCP.md)** *(AI 原生 stdio MCP 服务)* | 面向 Claude Code、Cursor、VS Code 与 Codex 暴露只读法国法条查询、引用图分析、五类缺陷分类学、统一定理库、法案废止 Linter 与三引擎劳动法实时求值。 | Python 3 标准库按行 JSON-RPC 2.0（本地走只读 DuckDB，CI/轻量克隆自动降级 JSON） | 提供 **`8` 个只读工具**与 **`2` 个 JSON 资源**（`codes-fr://taxonomy`、`codes-fr://theorems`），每次输出强制附带 `_meta_scope`。 |
| **5. [`scripts/`](scripts/) 与 [`docs/`](docs/WHITEPAPER.md)** *(零信任脚本审计与学术/立法产出)* | 构造统一缺陷与定理索引（[`build_catalogs.py`](scripts/build_catalogs.py)），剥离注释后对全部 `91` 个 `.lean` 文件执行 `sorry`/`native_decide`/自定义公理静态封禁及 `#print axioms` 核查（[`audit_all.sh`](scripts/audit_all.sh)），并沉淀技术白皮书与参议院修法备忘录。 | Bash、Python 3.12、Lean 4 `#print axioms`、LaTeX ([`whitepaper.tex`](docs/whitepaper.tex)) | 全量扫描 `91` 个 Lean 文件与 `35` 条已索引定理；输出参议院 *PJL 26-192* 质量报告 ([`memo_senat_pjl26_192_fr.md`](docs/outreach/memo_senat_pjl26_192_fr.md))。 |

---

## 2. Lean 4 形式化与工程检验核心能力

- **全 77 部法典内核一致性检验（`FrLawCorpus.lean`）**：不引入 Mathlib 等第三方重型依赖，在 Lean 内核以纯 `by decide` 完成对全部 `165,470` 条法条与 `220,355` 条结构引用边的扫描，与 Soufflé Datalog 结果 100% 比特级重合。
- **Base-256 GMP 逐字原文防漂移（[`Cite.lean`](fr-law-corpus/FrLawCorpus/Cite.lean)）**：将法国法条原文编码为小端 Base-256 大整数 `EncodedText`，使内核 `hasBytesAt` 退化为 `(code / 256^bytePos) % 256^len` 整数运算，在 `0.36 s` 内完成 *Code du travail* 与 **1958 年宪法**（第 `1`、`34`、`89` 条）共 `10` 项 `Says` 原文证明及 `T0` 现行有效证明 `all_canonical_in_force_T0`。
- **内核级法案修订与宪法保留条款检查（[`Bill.lean`](fr-law-corpus/FrLawCorpus/Bill.lean)）**：形式化 `abrogate` / `create` / `retargetRef` 操作并证明废止宪法条款会触发入向断链告警及第 1 条（不可分割民主世俗共和国）/ 第 89 条（共和政体不可修改 *forme républicaine du Gouvernement*）宪法保留条款警报。
- **零幸存内核变异测试（[`Mutation.lean`](fr-law-corpus/FrLawCorpus/Tests/Mutation.lean)）**：在 `NatTree` 检索、跨法典 CID、法定定义作用域以及 `10` 条 `Cite` 引文锚点上构造 **41 组**受控破坏测试（含字节篡改与偏移错位），内核证明 **0 幸存变异体（`41 / 41` 全部捕获）**。

---

## 3. 核心验证发现与五类缺陷分类学

### 分层验证结果汇总

| 组件 | 知识层级 | 关键已验证结论 |
| --- | --- | --- |
| **全法典 Datalog 审计** (`fr-law-linker/`) | `DETERMINISTIC_DATALOG` | **77** 部文本（`76` 部法典 + 宪法）、**165,470** 条有效法条、**1,050,212** 条 XML 链接在 **1.047 s** 内完成审计：**45,013** `internal_dangling`、**4,287** `abrogated_targets`、**1,074** `hierarchy_debt`、**1,185** `external_missing`、**75** 组引用强连通环（`174` 个节点）、**49,693** 条责任归因 `fault_blame`。 |
| **纯文本引文与外部引用审计** (`A3`) | `AUTOMATED_SILVER` | 抽取 **251,764** 条 F1 纯文本引用（**132,495** 条 XML 未链接）；**1,185** 条 F2 外部引用分类。三轮自动化子代理审计（`seed=20261212`，`human_expert_verified: false`）：**F1 = 80/80 (100.00%)**，**F2 = 55/60 (91.67%)**（并诚实披露 `UNCLASSIFIED` `4/9` 为弱分类）。 |
| **在审法案 CI (`PJL 26-192`)** (`A4`) | `DETERMINISTIC_DATALOG` | 完整 52 条版本（**426** 个修改从句、**29** 个整条级操作、约 `0.5 s` Soufflé 增量计算）：精确捕获第 34 条真实逗号排版笔误 **`L. 624-,6`**（`ANCHOR_NOT_FOUND`），以及跨 **6** 部法典共 **34** 条受波及在效法条（仅废止 `CSP L. 1111-24` 即波及 4 部法典 32 条）。 |
| **全语料 Lean 4 结构库** (`fr-law-corpus/`) | `KERNEL_VERIFIED_LEAN4` | **77** 个分片全部通过构建（`0 sorryAx` / `0 native_decide`），与 Soufflé 100% 一致；跨 26 部法典 **376** 个法定定义与 **692** 条引用中检出 **132** 条跨法典定义泄漏；`10` 项 `Says` 原文证明；`41 / 41` 变异全部消灭。 |
| **三引擎差分验证** (`fr-law-semantics/`) | `DIFFERENTIAL_ORACLE` | SWI-Prolog `CLP(Q)` 与 Lean 4 `QRat` 在 **15,000 / 15,000 (100.00%)** 测试向量上零偏差（`INTERNAL_DRIFT = 0`）；相对 `@socialgouv/modeles-social` **`0` 个资格/公式错误（`MODEL_BUG = 0`）**，清晰定位 `23` 个 `.5` 分浮点边界差（Slice 1）与 `775` 个“先四舍五入后翻倍”舍入顺序差（`766 + 9`，Slice 2），详见 [`audit/diff_audit.md`](fr-law-semantics/audit/diff_audit.md)。 |
| **全称定理与统一定理目录** | `KERNEL_VERIFIED_LEAN4` | **14** 条语义全称定理（仅依赖 `[propext, Quot.sound]`，含 2017 年马克龙改革非退步定理与 `L. 1226-14` 双倍占优定理）与 **21** 条语料定理共同收入 [`theorems_catalog.json`](fr-law-corpus/results/theorems_catalog.json)（总计 **35** 条），均通过 [`scripts/audit_all.sh`](scripts/audit_all.sh) 核验。 |

### Lexifina 五类统一缺陷分类（[`fault_taxonomy.json`](fr-law-corpus/results/fault_taxonomy.json) 共 `52,567` 项）

| 缺陷家族 | 数量 | 证据层级 | 构成说明 |
| --- | ---: | --- | --- |
| **`reference`**（引用断链） | `46,330` | `kernel_proved` | `45,013` 内部未解析引用 + `1,185` 未收录外部引用 + `132` 跨法典法定定义作用域越界 |
| **`outdated`**（过时废止） | `5,301` | `kernel_proved` / `datalog_mechanical` | `4,287` 指向 `ABROGE`/`PERIME` 已废止条文（内核证明）+ `1,014` 法规指向已废止上位条款 |
| **`logic`**（逻辑/结构冲突） | `933` | `datalog_mechanical` / `differential_oracle` | `75` 互相引用强连通环 + `60` 法律逆向援引下位行政法规 + `23` Slice 1 浮点差 + `775` Slice 2 预舍入差（`766 + 9`） |
| **`numbering`**（编号异常） | `3` | `datalog_mechanical` | `T0` 现行有效法条中 `3` 组重复规范编号组 |
| **`wording`**（措辞笔误） | `0` | `not_yet_automated` | **诚实披露边界**：尚未对全库 `165,470` 条法文开展自动化词法/拼写/大写笔误扫描 |

---

## 4. 快速开始与 AI / MCP 接入

```sh
# 1. 检查本机原生依赖环境（Soufflé、SWI-Prolog、Lean 4.35、Node、DuckDB、Python 3.12）
make check-env

# 2. 一键运行全部验证门禁（Workspace A + B + 77 部法典 Lean 语料库 + 公理审计 + MCP + Dashboard 接口测试）
make verify-all

# 3. 单独执行全 Lean 工作区零信任静态与公理审计（91 个 Lean 文件）
bash scripts/audit_all.sh       # 本地全量模式
bash scripts/audit_all.sh --ci  # 轻量 CI 子集模式

# 4. 启动本地 Web 看板与三引擎实时验证接口（http://127.0.0.1:8765）
make dashboard
```

### 通过 MCP 接入 Claude Code / Cursor / VS Code（详见 [`MCP.md`](MCP.md)）

```sh
# Claude Code 一键挂载只读 stdio MCP 服务（本地直连 DuckDB，无 DB 环境自动降级为 JSON）
claude mcp add --transport stdio codes-fr -- python3 "/path/to/codes-fr/mcp_server.py"
```

已开放 `8` 个只读 MCP 工具：`list_codes`、`search_articles`、`get_article`、`get_article_citations`、`get_fault_taxonomy`、`list_theorems`、`lint_bill_abrogations`、`eval_labor_law`。

---

## 5. 知识边界声明与可复现性

- **语料时间锁定**：全部统计基于官方 DILA 归档 [`Freemium_legi_global_20261108-140000.tar.gz`](fr-law-linker/data/raw/snapshot_meta.json)（`1,260,809,118` 字节，SHA-256 `90c9dc4a0a362943eef055881f00a727ac5d5f08fb9b4ec472e9da6da572bda2`），状态截至 `T0 = 2026-11-08`。
- **大型可重建文件排除策略**：`snapshot.duckdb`、`legi_raw.sqlite`、`fr-law-corpus/.lake/` 与三份超大确定性 CSV（`f1_plaintext.csv` 92.7 MB、`fault_blame.csv` 15.3 MB、`internal_dangling.csv` 12.6 MB）已通过 [`.gitignore`](.gitignore) 排除，可在本地从源归档重建；在无本地数据库时，[`corpus_api.py`](dashboard/corpus_api.py) 自动启用 `data_mode: "fallback_json"`。
- **完整重现步骤**：请查阅 [`REPRODUCE.md`](REPRODUCE.md)。

---

## 6. 仓库目录导航、引用与开源协议

- [`fr-law-linker/`](fr-law-linker/README.md) — Workspace A（DILA LEGI ETL、Soufflé 宏审计、F1/F2 抽取、法案 CI CLI、Lean 语料生成器 [`lean_gen/`](fr-law-linker/lean_gen/generate_corpus.py)）。
- [`fr-law-corpus/`](fr-law-corpus/README.md) — 可导入 Lean 4.35 结构库（`Basic.lean`、`Index.lean`、`Gen/C01..C77_*.lean`、[`Cite.lean`](fr-law-corpus/FrLawCorpus/Cite.lean)、[`Bill.lean`](fr-law-corpus/FrLawCorpus/Bill.lean)、[`Taxonomy.lean`](fr-law-corpus/FrLawCorpus/Taxonomy.lean)、[`Mutation.lean`](fr-law-corpus/FrLawCorpus/Tests/Mutation.lean)）。
- [`fr-law-semantics/`](fr-law-semantics/README.md) — Workspace B（原文溯源切片、SWI-Prolog 模型、Lean 4 `QRat` 模型与 14 条全称定理、15,000 向量三引擎差分测试）。
- [`dashboard/`](dashboard/) — 预聚合脚本（[`build_data.py`](dashboard/build_data.py)）、共享只读 API（[`corpus_api.py`](dashboard/corpus_api.py)）、HTTP 服务（[`server.py`](dashboard/server.py)）、前端（[`static/`](dashboard/static/index.html)）及测试（[`test_dashboard.py`](dashboard/test_dashboard.py)）。
- [`mcp_server.py`](mcp_server.py)、[`MCP.md`](MCP.md)、[`tests/test_mcp_server.py`](tests/test_mcp_server.py) — 零依赖 MCP 服务端、接入文档与协议/降级自动化测试。
- [`scripts/`](scripts/) — 统一目录构建脚本（[`build_catalogs.py`](scripts/build_catalogs.py)）与全工作区 Lean 零信任审计脚本（[`audit_all.sh`](scripts/audit_all.sh)）。
- [`docs/WHITEPAPER.md`](docs/WHITEPAPER.md)、[`docs/whitepaper.tex`](docs/whitepaper.tex)、[`docs/outreach/memo_senat_pjl26_192_fr.md`](docs/outreach/memo_senat_pjl26_192_fr.md) — 学术白皮书与法国参议院 *PJL 26-192* 法案质检备忘录。
- [`Makefile`](Makefile)、[`REPRODUCE.md`](REPRODUCE.md)、[`CITATION.cff`](CITATION.cff)、[`CHANGELOG.md`](CHANGELOG.md)、[`LICENSE`](LICENSE)（代码采用 MIT，DILA 官方数据适用 Etalab Licence Ouverte v2.0）、[`.github/workflows/ci.yml`](.github/workflows/ci.yml)。
