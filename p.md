以下为结合本机原生环境评估、LEGI 数据结构核查与法国劳动法语义校准后的 **v2.1 完整可执行方案**。核心演进包括：**物理拆分为两个解耦工作区**（消除五栈混编熵增）、**纯 macOS (`arm64`) 本机原生工具链**（免容器化，一次性前置装齐校验）、**复用 `legi.py` 解析底座并补全 HTML 表格交叉匹配与 DILA 哨兵边界**、**嵌入人类签字门禁与反凑数红线**、**收窄 F5 为条文级高确定性补丁**、**A1 通过后并行解锁 Workspace B**，以及**以 *Code du travail* 解雇赔偿金作为首个三方对拍切片（锁定 `@socialgouv/modeles-social` 为外部预言机，并以 2017 年马克龙劳动法改革作为修法差分定理）**。

---

## 一、 总体拓扑与工作区解耦契约

不再将所有技术栈揉进单仓库，而是按职责拆分为两个物理隔离的工作区，两者之间**仅通过不可变的 `data/snapshot.duckdb` 与 20 位 `LEGIARTI` ID 交互**：

* **Workspace A（`fr-law-linker`）**：全量 78 部法典的离线摄取、时态切片、Soufflé Datalog 宏观审计、F1/F2 可执行启发式分析，以及 F5 条文级法案补丁 CI。
  * *技术栈*：Python (`uv`) + `legi.py` + DuckDB + Soufflé Datalog。
* **Workspace B（`fr-law-semantics`）**：高封闭度法条切片的真·语义形式化、Prolog 分层探索、Lean 4 可废止逻辑定理证明，以及三方差分验证闭环。
  * *技术栈*：Lean 4（无 Mathlib，无外部 Lake 依赖）+ SWI-Prolog（`CLP(Q)` + `s(CASP)` 分层架构）+ Python (`Hypothesis`) + Node.js (`publicodes` + `@socialgouv/modeles-social`)。

### 基础设施前置要求（纯 macOS 本机原生工具链，免容器）

在启动各阶段编码任务前，由人工/初始化步骤在本机一次性装齐并固定全局二进制工具；进入开发执行阶段后，**Agent 严禁在任务中途自行调用 `brew` 或 `pack_install` 修改全局工具链**：

* **本机已具备**：
  * `uv`（自动托管 `python 3.12` 虚拟环境与依赖）
  * `duckdb` CLI 与 `sqlite3`
  * `node`（v26+）与 `npm`（用于驱动 `@socialgouv/modeles-social` 外部预言机）
* **一次性 Homebrew 安装（均已验证在 `homebrew-core` 提供 `arm64` 预编译 bottle）**：
  ```bash
  brew install souffle swi-prolog elan-init
  ```
* **工具链版本锁定与包验证**：
  * Lean 4 工具链固定：`elan toolchain install leanprover/lean4:v4.35.0`（或选定的稳定版，写死在 `lean/lean-toolchain`）。
  * SWI-Prolog `s(CASP)` 包安装与冒烟校验：`swipl -g "pack_install(scasp, [interactive(false)]), use_module(library(scasp)), halt."`；后续每次环境检查仅运行只读校验 `swipl -g "use_module(library(scasp)), halt."`。
* **磁盘空间预算**：DILA LEGI 压缩包、解压后 `legi_raw.sqlite` 与 `snapshot.duckdb` 合计占用较大，开始 Phase A0 前本机需预留 **>= 25 GB** 可用磁盘空间。

---

## 二、 `AGENTS.md`（写入两个仓库根目录的运行宪法）

将以下协议原样放入两个仓库根目录的 `AGENTS.md`，作为 AI Coding Agent 的最高行为约束：

```markdown
# AGENTS.md — Execution Constitution

## 1. Non-Negotiable Engineering Guardrails
1. **NO FORMALIZATION WASHING**: Never serialize raw statute text into Lean 4 string structs to check foreign keys or dangling links. All macro cross-reference and structural checks belong exclusively to DuckDB + Soufflé Datalog in Workspace A.
2. **EPISTEMIC SEPARATION**: Never merge counts across different evidence tiers. Every output artifact must live in its designated tier folder:
   - `results/datalog/` -> Deterministic facts derived from immutable T0 XML snapshot.
   - `results/heuristics/` -> Regex/NLP outputs; MUST ship with frozen-seed sample precision JSON.
   - `results/bills/` -> Patch simulation diffs with explicit `UnparsedClause` disclosure.
   - `results/semantics/` -> Three-way differential logs & Lean `#print axioms` proofs.
3. **ANTI-REWARD-HACKING RULE (CRITICAL)**: When a three-way differential test fails between our Lean/Prolog model and the official external oracle (`@socialgouv/modeles-social`, or `openfisca-france` for future tax/CSS slices), you are STRICTLY FORBIDDEN from modifying semantic rules solely to make tests pass. You MUST first read the exact French `LEGIARTI` text in `snapshot.duckdb`, classify the divergence in `audit/diff_audit.md` as `MODEL_BUG`, `EXTERNAL_ADMIN_RULE` / `CASE_LAW_RULE`, or `ORACLE_FLOAT_ROUNDING` (1-cent IEEE-754 JS float rounding artifact), and only patch code for `MODEL_BUG`.
4. **FULL PROVENANCE**: Every exported fault, rule, or counterexample must include the 20-char `LEGIARTI` ID and URL `https://www.legifrance.gouv.fr/codes/article_lc/{LEGIARTI}`.
5. **NEVER HAND-EDIT GENERATED ARTIFACTS**: Fix the upstream ETL, Datalog, Prolog, or Lean source and re-run `make`.

## 2. Human Checkpoint & Failure Protocol
- **HUMAN LOCK FILES**: Phases marked with `HUMAN_CHECKPOINT` cannot proceed until `audit/approvals/<checkpoint_id>.json` exists with `"status": "APPROVED"` and `"reviewer": "<non-agent-name>"`. Agent must NEVER fabricate or modify files under `audit/approvals/`.
- **RETRY CAP**: If any Exit Gate fails 3 consecutive times after targeted fixes, STOP immediately, write a concise root-cause report to `audit/BLOCKED_<phase>.md`, and exit with code 2 for human intervention.
- **BUILDER / VERIFIER ISOLATION**: Verification steps marked `[VERIFIER]` must be executed in a fresh session reading only source XML, code, and outputs—never the Builder's scratchpad or reasoning chain.
```

---

## 三、 共享数据契约与目录结构

### 1. 两个工作区的目录布局

```text
# Workspace A: fr-law-linker/
├── AGENTS.md
├── Makefile
├── pyproject.toml                  # uv: legi, duckdb, polars, lxml, pydantic, pytest
├── data/
│   ├── raw/                        # Freemium_legi_global_*.tar.gz + manifest.sha256 + snapshot_meta.json
│   ├── legi_raw.sqlite             # 由 legi.py 底座生成的原始镜像库
│   └── snapshot.duckdb             # 基准日 T0 只读切片库（向 Workspace B 暴露的唯一契约）
├── etl/
│   ├── build_snapshot.py           # 从 legi_raw.sqlite 按 T0 切片、DOM 交叉匹配表格并写入 DuckDB
│   ├── normalize.py                # NormLevel 与条号规范化器 + 50+ 边界测试
│   └── invariants.py               # 快照唯一性与完整性断言
├── datalog/
│   ├── audit.dl                    # 6 张宏观审计表的 Soufflé Datalog 规则
│   ├── export_facts.py             # DuckDB -> TSV 事实表
│   └── run_souffle.sh
├── analyzers/
│   ├── f1_plaintext.py             # 法语纯文本引文解析器（高精度保守提取）
│   ├── f2_classify_ext.py          # 未入索引外部引用归类器
│   └── sampler.py                  # 固定种子分层抽样与样本冻结
├── bills/
│   ├── schema.py                   # 条文级补丁代数 + UnparsedClause
│   ├── parse_bill.py               # 法国法案条文级补丁解析器
│   └── check_patch.py              # 补丁应用 + Soufflé 前后 Diff
├── audit/
│   ├── approvals/                  # 人类签字锁文件（Agent 只读）
│   ├── samples/                    # 冻结抽样 CSV 与人类判决 JSON
│   └── CORRECTIONS.md              # 历次模型修正前/后对比台账
└── results/
    ├── datalog/
    ├── heuristics/
    └── bills/

# Workspace B: fr-law-semantics/
├── AGENTS.md
├── Makefile
├── pyproject.toml                  # uv: duckdb, hypothesis, pytest
├── package.json                    # node: publicodes, @socialgouv/modeles-social
├── data/
│   └── snapshot.duckdb -> ../fr-law-linker/data/snapshot.duckdb  # 只读挂载
├── audit/
│   ├── approvals/                  # HUMAN_CHECKPOINT_2 签字锁
│   ├── slice_mapping.json          # LEGIARTI 字符区间 -> 规则 ID 文学锚定表
│   └── diff_audit.md               # 外部预言机差异归因台账
├── prolog/
│   ├── severance_slice.pl          # SWI-Prolog 分层模型：s(CASP) 资格与论证 + CLP(Q) 精确有理数计算
│   ├── eval_cli.pl                 # JSON stdin/stdout 评测入口（输出精确分数与 half-up 欧分）
│   └── cliff_finder.pl             # 门槛效应反例搜索与论证树导出
├── lean/
│   ├── lean-toolchain              # leanprover/lean4:v4.35.0（零外部 Lake 依赖）
│   ├── lakefile.toml
│   ├── Main.lean                   # 使用内置 Lean.Data.Json，编译为 lake exe severance-eval
│   ├── FrLaw/
│   │   ├── DefaultLogic.lean       # Catala 风格 DefaultRule 规则集 + empty / val / conflict 求值内核
│   │   ├── Domain.lean             # 轻量精确有理数 Rat、整数分币、月数工龄（严禁 Float）
│   │   ├── SeveranceSlice.lean     # 内嵌法语原文的 L.1234-9 + R.1234-1..4 与 2017 年旧法对照语义
│   │   └── Theorems.lean           # 无冲突、完备性、单调性/10年连续性、2017马克龙修法差分定理
│   └── scripts/check_axioms.lean   # #print axioms 零作弊断言脚本
├── diff/
│   ├── oracle_publicodes.mjs       # @socialgouv/modeles-social JSON stdin/stdout 外部预言机封装
│   └── three_way_diff.py           # 10,000 组共享 Hypothesis 向量三方对拍脚本
└── results/semantics/
```

### 2. 共享 DuckDB Schema（`data/snapshot.duckdb`）与审批锁格式

DuckDB 核心表保持 4 张精简表，并针对 DILA LEGI 真实 XML 结构明确字段来源：

* `codes`：含法典 `cid`、名称与 CGI 4 个独立 Annexes 的 `parent_code_cid` 归属。
* `articles`：含 `legi_id`、`norm_level`、`canon_num`、`section_id`、`etat`、`table_status`（`NONE` / `MIXED` / `TABLE_ONLY`）、`is_overseas_table`、`contenu_text`。
* `xml_links`：保留 `typelien`、`sens`、`in_table`。**关键 ETL 规则**：DILA 原始 `<LIEN>` XML 标签本身**不包含** `in_table` 属性（`<LIENS>` 与 `<BLOC_TEXTUEL>` 平行）；`in_table` 必须在 `build_snapshot.py` 中解析 `bloc_textuel` 的 HTML `<table>` DOM 后与 `<LIENS>` 交叉匹配派生。
* `external_index`：覆盖 LEGI 收录的 `LEGITEXT` 全量法典、已整编 LODA 文本及 1958 宪法（`LEGITEXT000006071194` / `JORFTEXT000000571356`）。**边界说明**：未整编的原始公报 `JORFTEXT` 仅存在于 JORF 数据集而不在 LEGI 中；Schema 与下游 Datalog 必须对此显式打标为 `UNCONSOLIDATED_JORF`（或可选拉取 JORF 元数据索引补充），严禁把合法的未整编 `JORFTEXT` 误报为“失效外部断链”。

人类签字锁文件格式（`audit/approvals/<checkpoint_id>.json`）：

```json
{
  "checkpoint_id": "HUMAN_CHECKPOINT_1",
  "status": "APPROVED",
  "reviewer": "Liang LIU",
  "reviewed_at": "2026-12-10T10:00:00Z",
  "artifact_sha256": "<sha256 of frozen verdicts or mapping file>",
  "notes": "Verified 80 gold samples; F1 precision 96.25%."
}
```

---

## 四、 Workspace A 执行计划：`fr-law-linker`（宏观静态链接器与立法 CI）

### Phase A0：本机环境核验与 `legi.py` 底座摄取

* **目标**：确认 macOS 原生工具链可用，跳过手写脆弱 XML 解析器，直接借助社区工具落盘原始库。
* **Agent 动作**：
  1. 运行 `make check-env`，断言本机原生工具版本满足要求（`uv` + Python 3.12、`souffle >= 2.4`、`swipl >= 9.2` 且 `use_module(library(scasp))` 通过、`lean`、`duckdb`、`sqlite3`、`node`），并校验磁盘剩余空间 **>= 25 GB**。
  2. 先对 `legi.py` 在 Python 3.12 / macOS `libarchive` 下做最小冒烟验证，确认无版本兼容阻塞。
  3. 从 `echanges.dila.gouv.fr/OPENDATA/LEGI/` 下载最新 `Freemium_legi_global_*.tar.gz` 到 `data/raw/`，写入 `manifest.sha256` 与 `snapshot_meta.json`（锁定基准日 `T0`）。
  4. 使用 `legi.tar2sqlite` 将压缩包导入 `data/legi_raw.sqlite`，并运行 `legi.anomalies` 将 DILA 上游源数据自带的已知异常保存到 `audit/upstream_dila_anomalies.txt`（避免后续把官方上游 Bug 误判为我方 ETL Bug）。
* **Exit Gate A0**：`make check-env` 全绿；`manifest.sha256` 校验通过；`data/legi_raw.sqlite` 非空且可查询；上游异常清单已存档。

### Phase A1：规范化模块与 3 部代表性法典试点（Pilot）

* **目标**：在全量跑批前，用法国最刁钻的 3 部法典把时态切片、HTML 表格归因与条号归一化打磨到零系统性误差。
* **Agent 动作**：
  1. 实现 `etl/normalize.py`：解析 `NormLevel`（`LO`、`L`、`R*`、`R`、`D`、`A`、`ANNEXE`、`UNPREFIXED`）与 `canon_num`（统一空格、点号、`1er`、`bis/ter/quater`），并编写至少 50 个 `pytest` 边界用例。
  2. 实现 `etl/build_snapshot.py --pilot`，从 `legi_raw.sqlite` 抽取基准日 `T0` 下 3 部试点法典——**Code civil**、**Code du travail**、**Code général des impôts（含 4 个 Annexes）**——及 `external_index` 写入 `data/snapshot.duckdb`。
  3. 在 `build_snapshot.py` 中落实四项硬逻辑：
     * **DILA 时态哨兵精确过滤**：严格处理 `date_fin` 为 `NULL` **以及 DILA 开放结束哨兵值 `2999-01-01`**，处理 `date_debut == date_fin` 与 `T0 == date_fin` 边界重叠，仅保留基准日 `T0` 唯一生效版本（防止 `VIGUEUR` 与 `VIGUEUR_DIFF` 撞车）；
     * **HTML 表格 DOM 交叉匹配**：解析 `bloc_textuel` 的 `<table>` 节点计算 `articles.table_status`（`NONE` / `MIXED` / `TABLE_ONLY`），并交叉匹配 `<LIENS>` 派生 `xml_links.in_table`，同时识别 *compteurs Lifou* 海外省适用性镜像表标记 `is_overseas_table = TRUE`；
     * **CGI 附表家族归属**：将 CGI 4 个独立 `LEGITEXT` 附表映射到同一个 `parent_code_cid` 家族，避免跨附表引用被误报为外部断链；
     * **`JORFTEXT` 索引边界标记**：明确区分可命中 LEGI 的 `LEGITEXT` 与未整编 `UNCONSOLIDATED_JORF`。
  4. 实现并运行 `etl/invariants.py`。
* **Exit Gate A1**：
  * `pytest etl/` 全部通过；
  * 时态唯一性断言通过：3 部法典中同一 `(code_cid, section_id, norm_level, canon_num)` 下处于 `VIGUEUR` 的重复记录必须全部能对应到 `upstream_dila_anomalies.txt` 或真实重号；
  * `[VERIFIER]` 独立会话随机抽检 20 条 `xml_links`，核对 `typelien='CITATION'`、`sens='source'` 及 `in_table` 与原始 XML/HTML 100% 一致。
* **并行解锁**：一旦 Exit Gate A1 通过，`data/snapshot.duckdb` 即已包含完整的 `Code du travail` 原文，**Workspace B（Phase B0）可立即与 A2–A4 并行启动**，无需等待全量 78 部法典与 A3/A4 完成。

### Phase A2：全量 78 部法典入库与 Soufflé Datalog 宏观审计

* **目标**：产出全法国现行法典的确定性静态链接报告（秒级运行，零 Lean 泡沫）。
* **Agent 动作**：
  1. 运行 `etl/build_snapshot.py --all`，将全部现行有效法典（约 75–78 部）与 1958 宪法导入 `data/snapshot.duckdb`。
  2. 实现 `datalog/export_facts.py` 与 `datalog/audit.dl`，通过 `datalog/run_souffle.sh` 生成 6 张隔离的确定性 CSV 报告至 `results/datalog/`：
     * `internal_dangling.csv`（强制拆分 `in_table=false` 正文断链与 `in_table=true` 表格断链）；
     * `abrogated_targets.csv`（现行条文引用已 `ABROGE`/`PERIME` 目标的僵尸引用）；
     * `hierarchy_debt.csv`（现行 `R.`/`D.`/`A.` 条例引用已废止 `L.` 条款，或 `L.` 反向引用低位阶条例）；
     * `external_missing.csv`（跨法引用未命中 `external_index`，显式剥离/标记 `UNCONSOLIDATED_JORF`，防止未整编公报文本干扰真缺失率）；
     * `citation_cycles.csv`（强连通分量互引环）；
     * `fault_blame.csv`（沿 `MODIFIE`/`CREE` 边追溯引入断链的最近 `JORFTEXT` 法律/政令，未整编 `JORFTEXT` 保留原 ID 与出处标记）。
  3. `[VERIFIER]` 独立会话从 `internal_dangling.csv` 与 `abrogated_targets.csv` 抽取 50 条记录，对照 `legi_raw.sqlite` 原文核验。若因我方 ETL 引起的系统性假阳性大于 5%，强制修复 ETL、在 `audit/CORRECTIONS.md` 记录旧/新数字对照并重跑 Phase A2。
* **Exit Gate A2**：Soufflé 总耗时小于 30 秒；每条输出均含合法 `LEGIARTI` ID 与 Légifrance URL；Verifier 确认 ETL 引起的假阳性率小于 5%。

### Phase A3：法语纯文本引文（F1）与外部归因（F2）+ `HUMAN_CHECKPOINT_1`

* **目标**：覆盖 DILA XML 漏标的纯文本引文，并用人类签字金标集彻底杜绝“LLM 自查自嗨”。
* **Agent 动作**：
  1. 实现 `analyzers/f1_plaintext.py`：解析 `contenu_text` 中的法语引文，显式处理范围展开（*« articles L. 123-1 à L. 123-5 »*）、回指（*« du présent code / dudit article »*）和并列列表。**策略锁定**：采用**高精度保守提取（宁缺毋滥）**，遇到歧义句式主动弃权而不硬猜，确保满足 >= 95% 人类核验精确率要求；结果写入 `results/heuristics/f1_plaintext.csv`。
  2. 实现 `analyzers/f2_classify_ext.py`：对 `external_missing.csv` 做机械分类（`EU_LAW`、`INTERNATIONAL_TREATY`、`TECHNICAL_STANDARD`、`REPEALED_OLD_CODE`、`UNLINKED_KNOWN_CODE`、`UNCONSOLIDATED_JORF`、`UNCLASSIFIED`），结果写入 `results/heuristics/f2_classified.csv`。
  3. 运行 `analyzers/sampler.py --seed 20261209`，冻结生成 80 条 F1 样本（4 类各 20 条）与 60 条 F2 样本至 `audit/samples/gold_to_review.csv`，随后**主动挂起并输出待人工审阅清单**。
* **`HUMAN_CHECKPOINT_1`（人工金标或降级银标二选一）**：默认模式由人类法律审阅者对照原文在 `gold_to_review.csv` 填写 `TRUE/FALSE` 判决并写入 `audit/approvals/HUMAN_CHECKPOINT_1.json` 签字解锁（`make a3-verify-gold`）。若项目所有者因非法律专业无法人工核验，可按显式授权执行 **`AUTOMATED_SILVER` 降级银标模式**（`make a3-verify` / `--mode silver`）：通过 DuckDB `T0` 原文反查（`analyzers/silver_audit.py`）+ 独立只读 `[VERIFIER]` 子代理对 140 条样本逐条核验并写回 `audit/samples/silver_audit_140.csv`，绝不伪造人类审批锁，同时在 `results/heuristics/precision_report.json` 中显式标记 `"audit_tier": "AUTOMATED_SILVER"` 与 `"human_expert_verified": false`。
* **Exit Gate A3**：审批锁或银标校验通过；F1 核验精确率大于等于 95%（否则迭代规则并用新随机种子重新抽样复核）；F2 中精确率低于 80% 的类别在汇总 JSON 与报告中显式标注为弱类。

### Phase A4：收窄边界的条文级立法 CI（F5）

* **目标**：用高确定性的条文级补丁跑通“待审法案 → 静态波及面预警”闭环，不碰易出错的深层嵌套款/项改写。
* **Agent 动作**：
  1. 从国民议会/参议院开放数据选取一部**包含足够整条废止/新增/重写条款的近期真实法案或整编法令切片**（如 *loi de simplification* 或 *ordonnance* / 重编法案，约 20–40 个涉及修改现行法典的条款，避免普通法案因 90% 为局部文字微调导致有效补丁过少），存档至 `bills/raw/`。
  2. 在 `bills/schema.py` 仅定义 4 种明确操作：`RepealArticle`、`InsertArticle`、`ReplaceArticle` 和 `UnparsedClause`。凡涉及复杂的局部款/项文字替换（如 *« Au b du 2° du III... »*），一律显式归入 `UnparsedClause` 并在报告中诚实列明覆盖率，绝不猜测。
  3. 实现 `bills/parse_bill.py` 与 `bills/check_patch.py`：将补丁作用于 `T0` 内存视图并重跑 Soufflé，输出 `results/bills/lint_report.json`（包含 **L1 目标存在性**、**L2 新增条文引文有效性**、**L3 全库 78 部法典对被废止条文的引用波及清单**）。
* **Exit Gate A4**：`[VERIFIER]` 100% 核对所有 `RepealArticle` 及全部已解析操作与法案法语原文一致；L3 波及清单每行均附带被引法条与引用方正文摘录。

---

## 五、 Workspace B 执行计划：`fr-law-semantics`（闭环语义形式化与三方对拍）

### Phase B0：锁定高封闭度切片与文学锚定 + `HUMAN_CHECKPOINT_2`（可在 A1 通过后并行启动）

* **目标**：选用行政通函干扰极小、逻辑高度自洽的法典切片作为首个垂直样板，并在写第一行逻辑代码前先锁死法条语义映射与边界作用域。
* **选定切片**：**法国《劳动法典》（Code du travail）法定解雇赔偿金（Indemnité légale de licenciement）**，涵盖 `art. L. 1234-9` 及 `art. R. 1234-1` 至 `R. 1234-4`。
* **Agent 动作**：
  1. 从只读挂载的 `data/snapshot.duckdb` 提取上述 5 条法规在基准日 `T0` 的完整法语原文及 20 位 `LEGIARTI` ID。
  2. 编写结构化文学锚定文件 `audit/slice_mapping.json`，将每条规则、前置条件、豁免条件和数学公式绑定到精确的 `LEGIARTI` ID 及字符起止偏移。该映射**必须显式锁定以下 4 项法定细节与作用域边界**：
     * **`R. 1234-4` 1° 不足 12 个月工龄特例**：当在职总月数在 8–11 个月区间时，12 个月基准均值改按**解雇前全部在职月数的月均工资**计算（不得除以 12）；
     * **`R. 1234-4` 2° 近 3 个月奖金按比例折算（*prorata temporis*）**：近 3 个月内发放的年度性或非月度常规奖金，计入近 3 个月工资均值时**只能按 `3/12` 折算**，不得全额计入；
     * **双工龄时间点模型**：显式区分 `eligibility_months`（解雇信寄出日连续工龄，用于判断 `>= 8` 个月资格）与 `calculation_months`（预告期届满日工龄，用于分段计算金额），或在 `slice_mapping.json` 中显式锁定两者字段定义；
     * **显式作用域排除声明（Scope Exclusions）**：排除工伤/职业病不胜任双倍赔偿（`L. 1226-14`）、全时/非全时交替工龄折算（`L. 3123-5`），以及更优集体协议（*convention collective*）覆盖条款。
  3. **主动挂起**，等待人类复核法条解读。
* **`HUMAN_CHECKPOINT_2`（强制人类介入）**：人类审阅者逐条核对 `slice_mapping.json` 与法语原文无遗漏、无误读，签署 `audit/approvals/HUMAN_CHECKPOINT_2.json`。
* **Exit Gate B0**：审批锁文件校验通过且 `slice_mapping.json` SHA-256 与锁文件一致。

### Phase B1：SWI-Prolog 分层模型（`s(CASP)` 资格推理 + `CLP(Q)` 精确有理数）

* **目标**：利用逻辑编程验证可废止优先级、精确有理数边界与可解释论证树，同时规避 `library(clpq)` 直接嵌入 `s(CASP)` 规则体导致的求解器不兼容问题。
* **Agent 动作**：
  1. 编写 `prolog/severance_slice.pl`，强制采用**两层清晰解耦架构**：
     * **可废止资格层（`s(CASP)`）**：编码 CDI 合同资格、满 8 个月门槛（`eligibility_months >= 8`）与 `faute grave` / `faute lourde` 豁免覆写，并导出自然语言论证树；
     * **精确数值层（`library(clpq)`）**：用有理数约束编码 `< 12` 个月实发均值、近 3 个月年度奖金 `3/12` 折算、两档参考工资取大、前 10 年 `1/4` 与超 10 年 `1/3` 分段计算，零浮点舍入漂移。
  2. 编写 `prolog/cliff_finder.pl`：自动搜索输入空间中的不连续跳变点（例如 `eligibility_months` 从 7 跨到 8 的资格悬崖、120 个月分界点连续性验证），并导出 5 组典型员工画像的自然语言论证树至 `results/semantics/prolog_justifications.txt`。
  3. 编写 `prolog/eval_cli.pl`：提供标准化 JSON stdin/stdout 评测接口，接收员工参数结构体，在 `eligible` 时**同时输出精确有理数分子/分母（`exact_num`、`exact_den`）与确定性 half-up 舍入欧分（`cents_half_up = (2*num + den) // (2*den)`）**，或不满足资格时输出 `ineligible` 原因。
* **Exit Gate B1**：Prolog 单元测试覆盖 0 个月、7 个月、8 个月、10 个月（`< 12` 月特例）、10 年整（120 个月）、10 年零 5 个月（125 个月）、`faute grave`、`faute lourde`、近 3 个月发放年度奖金需按 `3/12` 折算等全部边界并全绿；`cliff_finder.pl` 正确定位 8 个月法定门槛并在 8 个月及以上区间证明无工龄倒挂。

### Phase B2：Lean 4 真·语义编码与可执行二进制导出

* **目标**：构建无浮点、强类型、无外部 Lake 依赖、非平庸可废止逻辑内核，并编译为原生可执行程序以供三方对拍。
* **Agent 动作**：
  1. 编写 `lean/FrLaw/DefaultLogic.lean`：采用 **Catala 风格真可废止规则演算**，将主规则、`faute grave` 豁免、`faute lourde` 豁免、以及资格前置条件定义为独立的 `DefaultRule` 声明集合与显式优先级/覆写偏序，`evalDefault` 必须动态检查规则冲突与缺省（返回 `DefaultRes.empty | DefaultRes.val | DefaultRes.conflict`）。**严禁将规则折叠为嵌套 `if ... then ... else ...`**（否则定理 1/2 将退化为毫无含金量的 `rfl` 重言式）。
  2. 编写 `lean/FrLaw/Domain.lean`：实现轻量精确有理数 `Rat`（分子 `Int`/分母 `PosNat` 或同分母精确整数分币表示），工龄以月数 `Nat` 表示，**严禁使用 `Float` 或以 `String` 代替枚举类型**，不引入 Mathlib。
  3. 编写 `lean/FrLaw/SeveranceSlice.lean`：逐段以注释内嵌 `LEGIARTI` 法语原文，忠实编码 `slice_mapping.json` 的现行规则（含 `< 12` 月实发均值与 `3/12` 年度奖金折算），并同步编码 **2017 年马克龙改革前的旧法版本**（供 Phase B4 定理 4 对照证明）。
  4. 编写 `lean/Main.lean`：直接调用 Lean 4 内置 `Lean.Data.Json`（零外部 Lake 包依赖），实现与 `prolog/eval_cli.pl` 完全一致的 JSON stdin/stdout 评测协议（输出 `exact_num`、`exact_den`、`cents_half_up` 或 `ineligible`），通过 `lake build` 编译出 `severance-eval` 二进制文件。
* **Exit Gate B2**：`lake build` 零警告通过；`severance-eval` 通过全部与 Phase B1 相同的边界单元测试。

### Phase B3：10,000 组共享向量的三方差分验证（核心防线）

* **目标**：确保 **Prolog 模型、Lean 4 编译产物、以及法国劳动部官方 `@socialgouv/modeles-social`（Publicodes 引擎）** 三方在相同输入空间上严格对齐，彻底堵死“翻译层 TCB 漏洞”与“双语实现漂移”。
* **Agent 动作**：
  1. 编写 `diff/oracle_publicodes.mjs`：通过 Node.js 驱动 `@socialgouv/modeles-social` 暴露与 `eval_cli.pl` / `severance-eval` 同构的 JSON stdin/stdout 评测接口（未来扩展至 CGI 个税切片时再按需接入 `openfisca-france`）。
  2. 编写 `diff/three_way_diff.py`：利用 `Hypothesis` 生成 **10,000 组**覆盖极值、临界值（7/8 个月、8–11 个月 `< 12m` 区间、119/120/121 个月、零工资、近 3 个月常规薪资激增 vs 年度奖金 `3/12` 折算）与随机组合的员工案例，保存固定种子向量集。
  3. 对每一组向量同时调用 ① `prolog/eval_cli.pl`、② Lean `severance-eval`、③ `diff/oracle_publicodes.mjs`，并严守**反凑数红线**：
     * Prolog 与 Lean 之间必须在**精确有理数 `(exact_num, exact_den)`** 与 **`cents_half_up`** 两个层面均达成 **100.00% 精确一致**；出现哪怕 **1 例**偏差即直接判定 `INTERNAL_DRIFT` 阻断，必须查明并归零；
     * 若我方双模型一致但与 `@socialgouv/modeles-social` 存在偏差，必须对照 `snapshot.duckdb` 原文在 `audit/diff_audit.md` 逐类定性为 `MODEL_BUG`（修复代码）、`EXTERNAL_ADMIN_RULE` / `CASE_LAW_RULE`（如判例补充口径，保留法条原貌并在文档中显式记录差异条件）或 `ORACLE_FLOAT_ROUNDING`（仅由 JS IEEE-754 浮点精度引起的 1 欧分舍入差）。
* **Exit Gate B3**：Prolog 与 Lean 4 在 10,000 组向量上达成 **100.00% 精确有理数与欧分一致**；`MODEL_BUG` 类外部偏差归零；所有 `EXTERNAL_ADMIN_RULE` / `CASE_LAW_RULE` / `ORACLE_FLOAT_ROUNDING` 均有原文与出处记录在 `audit/diff_audit.md`。

### Phase B4：Lean 4 全称定理证明与零公理核验

* **目标**：在精确有理数语义上（并验证 `cents_half_up` 保持单调性）产出 SQL、Python 与 LLM 绝对无法提供的全称数学证明。
* **Agent 动作**：
  1. 在 `lean/FrLaw/Theorems.lean` 形式化并证明以下四类定理：
     * **定理 1（无冲突性 / Conflict-Freedom）**：基于真实 `DefaultRule` 规则集求值器，证明对所有合法员工状态 `e : EmployeeCase`，`evalSeverance e` 永不返回 `DefaultRes.conflict`；
     * **定理 2（完备性 / Exhaustiveness）**：证明对所有属于切片适用范围的员工状态，`evalSeverance e` 永不返回 `DefaultRes.empty`；
     * **定理 3（分段单调性与 10 年边界连续性）**：固定参考工资且无严重过错时，在 `eligibility_months >= 8` 且工龄递增区间内，赔偿金关于工龄月数单调不减，且在 120 个月（10 年）分界点斜率由 `1/48` 平滑升至 `1/36`、不存在向下跳崖（同时证明 `cents_half_up` 保持单调不减）；并形式化构造 **7 个月到 8 个月的法定悬崖反例见证**；
     * **定理 4（2017 年马克龙劳动法改革差分定理 / *Ordonnance n° 2017-1387* & *Décret n° 2017-1398*）**：形式化对比改革前旧法（满 `12` 个月起算、前 10 年每年 `1/5` 月薪、10 年以上每年 `1/5 + 2/15 = 1/3` 月薪）与现行新法（满 `8` 个月起算、前 10 年每年 `1/4` 月薪、10 年以上每年 `1/3` 月薪），**全称证明** $\forall e,\ \text{post2017}(e) \ge \text{pre2017}(e)$（无任何隐性受损群体），并构造严格受益见证（如 9 个月工龄员工从无资格变为获赔，5 年工龄员工由 `1` 个月增至 `1.25` 个月参考工资）。
  2. 运行 `lean/scripts/check_axioms.lean`，对上述所有定理打印依赖公理并写入 `results/semantics/lean_axioms_report.txt`。
* **Exit Gate B4**：`lake build` 全绿；`lean_axioms_report.txt` 中零 `sorryAx`、零 `Lean.ofReduceBool`（零 `native_decide`）、零自定义公理；生成最终人类可读摘要报告 `results/semantics/executive_summary.md`（每条定理附通俗法学解释与可复核事实案例）。

---

## 六、 阶段门禁与失败熔断总表

| 阶段 | 工作区 | 核心交付物 | 自动化校验命令 | 是否需要人类签字 / 调度说明 |
| --- | --- | --- | --- | --- |
| **A0** | `fr-law-linker` | `legi_raw.sqlite` + `manifest.sha256` + 上游异常清单 | `make a0-verify` | 否（校验原生 macOS 工具链与 25GB 空间） |
| **A1** | `fr-law-linker` | `normalize.py` + 3 法典 `snapshot.duckdb` + 表格交叉匹配 | `make a1-verify` | 否（独立 Verifier 抽检 20 条；**通过即解锁 B0 并行**） |
| **A2** | `fr-law-linker` | 全量 78 法典 + Soufflé 6 张确定性审计 CSV + `CORRECTIONS.md` | `make a2-verify` | 否（独立 Verifier 抽检 50 条） |
| **A3** | `fr-law-linker` | F1 保守纯文本提取 + F2 外部归因 + 140 条样本审计 | `make a3-verify` (`--mode silver`) / `make a3-verify-gold` | **已降级为 `AUTOMATED_SILVER`（DuckDB + 独立 Verifier）；保留 `HUMAN_CHECKPOINT_1` 金标通道** |
| **A4** | `fr-law-linker` | 简化/整编法案条文级补丁器 + L1/L2/L3 影响面报告 | `make a4-verify` | 否（Verifier 100% 核对废止项） |
| **B0** | `fr-law-semantics` | 劳动法解雇赔偿金原文提取 + `slice_mapping.json`（含 `R.1234-4` 细则） | `make b0-verify` | **是（`HUMAN_CHECKPOINT_2`，A1 后即可启动）** |
| **B1** | `fr-law-semantics` | SWI-Prolog (`s(CASP)` + `CLP(Q)` 分层) 模型 + 论证树 + CLI | `make b1-verify` | 否 |
| **B2** | `fr-law-semantics` | Catala 风格 Lean 4 默认逻辑 + 精确有理数 + `severance-eval` | `make b2-verify` | 否 |
| **B3** | `fr-law-semantics` | 10,000 向量三方对拍（`@socialgouv/modeles-social`）+ `diff_audit.md` | `make b3-verify` | 否（遇 `EXTERNAL_ADMIN_RULE` 需人工复查摘要） |
| **B4** | `fr-law-semantics` | 4 类全称定理（含 2017 马克龙修法定理）+ `#print axioms` 零作弊报告 | `make b4-verify` | 否 |

---

## 七、 对 v2.1 Plan 的复核评估

### v2.1 已补充解决的关键工程问题

1. **纯本机工具链可行性经实测确认**：在 macOS (`arm64`) 上 `souffle`、`swi-prolog`、`elan-init` 均已验证存在 `homebrew-core` 预编译 bottle，`uv`、`duckdb`、`sqlite3`、`node`、`npm` 均已就绪，免除了引入容器运行时的新增运维负担。
2. **修复了 LEGI 与劳动法切片的隐性偏差**：提前补齐 `xml_links.in_table` 的 HTML `<table>` DOM 派生逻辑、`2999-01-01` 时态哨兵、`UNCONSOLIDATED_JORF` 索引边界，以及 `R. 1234-4` 的 `< 12` 个月均值和近 3 个月年度奖金 `3/12` 折算规则。
3. **锁死外部预言机与高含金量定理**：Workspace B 首个切片直接锁定 `@socialgouv/modeles-social`（Node/Publicodes），Lean 4 采用无 Mathlib 精确有理数 + 真规则集 `DefaultLogic`（防止 `rfl` 洗白），并将定理 4 落地为真实 **2017 年马克龙劳动法改革**对照证明。

### 仍需关注的 4 个残余风险

1. **两个人类签字节点不可省**：`HUMAN_CHECKPOINT_1`（人工审 140 条文本引文样本）和 `HUMAN_CHECKPOINT_2`（审 5 条劳动法条文与 `R. 1234-4` 细则映射）各需人类投入约 30–60 分钟，是学术与工程可信度的底线成本。
2. **`legi.py` 在 Python 3.12 + macOS 下的运行状态**：`Legilibre/legi.py` 上游更新较慢，Phase A0 必须先做最小解压/SQLite 冒烟校验并保留 `audit/upstream_dila_anomalies.txt`，防止把上游/依赖兼容问题带入下游。
3. **SWI-Prolog 11.x 上 `scasp` Pack 的兼容性**：Homebrew 当前提供 `swi-prolog 11.0.1`，必须在正式开启 Phase B1 前通过 `swipl -g "use_module(library(scasp)), halt."` 一次性验证 `scasp` pack 在原生环境下的安装与加载稳定。
4. **未整编 `JORFTEXT` 的可选覆盖范围**：Phase A2 先用 `UNCONSOLIDATED_JORF` 隔离未入 LEGI 的原始公报引文以保零误报；若后续希望追溯原始未整编公报标题，再按需增量引入 JORF 元数据表即可。
