# Tradex 跨境电商 Agent

基于 [AgentScope 2.0](https://github.com/agentscope-ai/agentscope) 的跨境电商购物 Agent MVP：一个「超级框」式买家助手，用自然语言完成**找商品、比价、算到手价、咨询品类、下单与售后**的全流程。

后端采用 DDD 洋葱架构，主 Agent（`CommerceConcierge`）可直接干简单任务，必要时把独立子任务并发派发给专家子 Agent（`SearchAgent` 商品检索 / `TradeAgent` 下单交易）。前端是 React + AG-UI 的实时会话工作台。

![Tradex 应用总览](assets/readme/globex-app-overview.png)

## 核心能力

- **商品检索**：embedding 向量召回 + 可选 rerank 精排的两阶段链路，结构化硬约束过滤（价格上限、目的国可达），命中商品自动内联到手价（小计 + 运费 + 关税）。
- **商品展示图片**：离线生成 4×4 图集（sprite sheet）+ 注册表映射，前端按 SVG 视口裁格展示；接口 `GET /commerce/product-media` 只公开映射且标记 `image_kind: "illustration"`，示意非实拍，不参与模型输入。
- **多轮会话与规划**：每个会话一个主 Agent 实例，落盘恢复；3 步以上任务自动建任务清单，多子任务同轮并发派发。
- **长期买家记忆**：偏好提炼后写入向量库（`buyer_memory.db`，每位买家上限 200 条），按本轮 query 语义相关性注入；`dislike` 作为硬约束全量保留。
- **品类知识库（RAG）**：热卖款型、参数判断口径、价格区间、避坑与跨境通则，支持按证据 ID 回读依据。
- **下单与交易**：下单意向确认卡、订单查询、取消与售后；交易权威数据由外置公共服务集中持有。
- **扩展系统**：可安装 Skill / MCP 连接器形式的扩展，支持版本、脚本试跑与沙箱。
- **上下文治理**：分层策略 + 压力裁剪 + 摘要压缩 + token 预算计量，保护完整近期轮次。
- **工程安全网（Harness）**：对上下文、Prompt、工具合同、循环保护、缓存、预算等做确定性安全契约 + 真实模型冒烟评测，收益门禁拦截无收益改动。
- **可观测**：OpenTelemetry / Langfuse 端到端 Trace，日志带 request/task/session/trace 关联。
- 可选增强：Redis 缓存与队列削峰、本地语音输入（ASR）、多模态图片搜索、Web 搜索（Tavily）。

## 架构分层

```
app/
  presentation/     FastAPI 路由、WebSocket 事件流、AG-UI 协议、DTO
  application/      用例编排、Agent（main/search/trade）、工具、Prompt、记忆、Harness
  domain/           领域模型与端口（catalog / order / buyer / session / queue / shipping）
  infrastructure/   LLM、向量库、重排、缓存、队列、持久化、安全、追踪等适配器
packages/agent-core 公共 Agent 技术底座（context / model_protocol / usage / guards /
                    skills / retrieval / distribution），以 editable 依赖安装
frontend/           React + Vite + AG-UI 实时工作台
scripts/            启动器、评测、检索服务、种子数据与运维脚本
eval/               评测集与原始验证证据（eval/verification/）
knowledge/          品类与跨境政策知识资料
configs/            模型目录与部署模板
docker/             docker-compose 宿主编排
vendor/             锁定的内部服务分发包（commerce-service / category-knowledge-service）
```

交易与知识服务以「外置服务」形式接入：`commerce-service`（交易中心）与 `category-knowledge-service`（品类知识），通过 `COMMERCE_SERVICE_URL` / `KNOWLEDGE_SERVICE_URL` 连接；独立部署时用 `--extra local` 在本机拉起。

## 技术栈

- 语言 / 运行时：Python `>=3.11,<3.14`（推荐 3.11）、[uv](https://docs.astral.sh/uv/)；前端 Node + TypeScript + Vite + React 18
- Agent 框架：`agentscope==2.0.8`
- Web：FastAPI + Uvicorn + WebSocket；会话协议 AG-UI（`ag-ui-protocol`）
- 存储 / 中间件：SQLite（宿主状态）、Qdrant（向量）、Redis（缓存 / 队列）
- 模型：OpenAI 兼容网关（LLM / Embedding）+ 可选 Reranker（`flat` / `dashscope` 协议）

## 快速开始（本机独立运行）

前置：Python 3.11、`uv`；前端另需 Node 18+。（Qdrant / Redis 可选，缺省用本地嵌入模式与进程内直跑。）

```bash
# 1. 安装依赖（含本机交易 / 知识服务）
uv sync --frozen --extra local

# 2. 初始化独立运行目录（--demo 会创建 12 条合成演示商品、模拟支付与退款）
uv run --frozen --extra local python scripts/dev.py init --demo

# 3. 填写后端 .env（首次 init 会从 .env.example 生成），至少配置：
#    LLM_BASE_URL / LLM_API_KEY / LLM_MODEL
#    （可选）EMBEDDING_* / RERANKER_* / REDIS_URL / QDRANT_URL

# 4. 配置与依赖检查（不校验密钥有效性与外部连通性）
uv run --frozen --extra local python scripts/dev.py check

# 5. 启动后端（commerce + knowledge + tradex 三个进程，终端需保持运行）
uv run --frozen --extra local python scripts/dev.py start
```

`--demo` 只写入 12 条合成演示商品。若要让完整目录（3,700 SPU / 7,105 SKU）都能真实走通下单链路，把目录整份写入本地交易库：

```bash
uv run --frozen --extra local python scripts/seed_full_catalog.py
```

脚本会先用 SQLite backup API 备份 `commerce.sqlite3`，再在单事务内按 `(sourceId, sourceSkuId)` 唯一性重建 `merchant_products`，售价/币种/库存取自目录原值。

前端另开一个终端：

```bash
npm --prefix frontend install
npm --prefix frontend run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

- 后端：http://127.0.0.1:8000 （健康检查 `/health`）
- 前端：http://127.0.0.1:5173

`scripts/dev.py` 支持 `init / check / start / status / stop`；`--external` 表示只起 Tradex 并连接 `.env` 中已有的外置中台，`--runtime-dir` 指定独立运行目录（默认 `runtime/local`）。

### Docker Compose

```bash
export LLM_BASE_URL=<网关地址> LLM_API_KEY=<密钥>
export COMMERCE_SERVICE_URL=<交易中心> COMMERCE_BUYER_TOKEN=<买家网关令牌>
docker compose -f docker/docker-compose.yaml up -d --build
```

编排会拉起 `app`（API）+ `worker`（队列消费）+ `redis` + `qdrant` + `frontend`。敏感配置一律走环境变量注入，不落盘。

## 环境变量

模板见 [.env.example](.env.example)，分类包括：

- `LLM_*`：OpenAI 兼容网关的主/回退模型与并发闸门
- `EMBEDDING_*` / `QDRANT_*` / `RERANKER_*`：检索链路（换 embedding 模型须同步调整维度与集合名）
- `COMMERCE_*` / `KNOWLEDGE_*`：外置交易与知识服务地址及角色令牌
- `REDIS_URL`、`QUEUE_*`：缓存与队列削峰
- `CONTEXT_*`、`TOKEN_BUDGET_*`：上下文预算与裁剪策略
- `IDENTITY_*`、`SESSION_OWNER_BINDING`：演示 / HMAC 身份与会话归属绑定
- `ASR_*`、`MULTIMODAL_*`、`TAVILY_API_KEY`：可选能力
- `LANGFUSE_*` / `OTEL_*`：可观测

> 凭据、真实数据库与买家原文**不得**写入记录、示例或版本库；模板 `.env.example` 只保留空密钥。

## 测试与评测

```bash
# 公共底座单测
make test-core

# Harness 评测（修改上下文治理 / Prompt / 工具合同 / 循环保护 / 缓存 / 预算等后必须运行）
make eval-harness              # 安全契约 + 真实模型冒烟 + 同源码证据校验
make eval-harness-release      # 启用默认策略/阈值/模型前的收益门禁
```

- 商品召回评测（模块级，不过 HTTP / 不过 Agent / 不调 LLM）：

  ```bash
  uv run python -m scripts.eval.run_product_recall --strategy embedding_only --report-dir eval/verification/recall
  ```

  支持 `embedding_only | embedding_rerank | keyword_2gram | bm25 | hybrid_rerank` 等策略，输出带 manifest 的 Markdown 报告。

- 原始证据统一放在 [`eval/verification/`](eval/verification/)，保留原始日志、失败样本与指纹，不因整理文档而改写历史证据。

## HTTP 接口（节选）

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/commerce/intents` | 提交买家意图，同步返回最终回复 |
| POST | `/commerce/intents/async` | 异步提交，返回 `task_id` |
| GET | `/commerce/tasks/{task_id}` | 查询任务状态（queued/running/done/failed） |
| WS | `/commerce/events` | 订阅会话事件流 |
| GET | `/commerce/orders/{order_id}` | 查询订单 |
| POST | `/commerce/orders/{order_id}/cancel` | 取消订单 |
| GET | `/commerce/product-media` | 商品展示图片注册表（示意图，不含买家信息，可短时缓存） |
| GET | `/health` | 健康检查（含依赖连通性与队列深度） |

## 工程协作约定

详见 [AGENTS.md](AGENTS.md)。要点：

- 交流与文档使用简体中文；代码标识符保持英文。
- 改动交付前记入 `docs/改动记录/YYYY-MM-DD/功能点.md`（Asia/Shanghai），记录需求、变更、关键源码、验证证据、未完成项与启用/回滚方式。
- 修改 Harness 覆盖范围（上下文治理、Prompt、工具合同、Skill/记忆注入、循环保护、模型缓存、预算计量）必须附带评测对照。
- 不把凭据、真实数据库或买家原文写入记录与版本库；CI 含 gitleaks 凭据扫描。

## 说明

本仓库是教学 / 演示性质的 MVP：`--demo` 初始化的是**合成商品、售价与库存**，不对应真实平台商品或经营记录；仓库内的评测数据与知识资料亦为合成或脱敏内容。
