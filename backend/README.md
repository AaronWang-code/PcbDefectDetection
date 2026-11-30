# PCBGuard Backend

本地启动、SQLite 配置和前后端联调步骤见 [根目录 README](../README.md#快速启动)。

模型权重路径由 `MODEL_YOLO11L_WEIGHTS` 和 `MODEL_RTDETR_WEIGHTS` 指定。
当 YOLO 权重缺失而 RT-DETR 权重存在时，RT-DETR 自动成为默认模型。
通过 `MODEL_RTDETR_PYTHON` 可以指定独立的 RT-DETR 推理环境。
源码和权重的目录结构见 [RT-DETR 检测模型](../README.md#rt-detr-检测模型)。

## LangChain 多 Agent

在 `.env` 中配置 OpenAI 或兼容接口：

```dotenv
OPENAI_API_KEY=your-key
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_CHAT_MODEL=gpt-4o-mini
OPENAI_EMBEDDING_MODEL=text-embedding-3-small
```

使用 DeepSeek 兼容接口时可配置：

```dotenv
OPENAI_BASE_URL=https://api.deepseek.com
OPENAI_CHAT_MODEL=deepseek-flash
KNOWLEDGE_USE_EMBEDDINGS=false
```

DeepSeek 当前不提供 OpenAI 兼容的 Embeddings 接口，因此关闭向量调用后，知识库使用
本地关键词检索，检索结果仍交给 DeepSeek 子 Agent 生成答案。
当前 DeepSeek 模型默认开启思考模式；项目在 DeepSeek 接口下会关闭思考模式，
以支持主 Agent 的强制工具调用。

主监督 Agent 只暴露三个工具：`pcb_detection_agent`、`knowledge_qa_agent` 和
`history_report_agent`。分别负责 PCB 检测、知识库 RAG 问答以及按历史检查结果生成
PDF。知识文件放在 `backend/knowledge`，支持 UTF-8 Markdown、文本和 PDF。

Agent 编排采用端口/适配器架构。`orchestrator.py` 只依赖 `DetectionPort`、
`KnowledgePort`、`ReportPort` 三个抽象接口；SQLAlchemy、YOLO、MinIO、知识检索和
ReportLab 实现在 `adapters.py` 中，由 `wiring.py` 在应用边界注入。替换推理服务、
向量库或 PDF 引擎时不需要修改主 Agent。

### AGENTS.md 与 Skills

课程要求的 Agent 总规范位于 `backend/AGENTS.md`。标准文件名是复数形式
`AGENTS.md`，它包含架构约束、强制路由、安全规则、数据隔离和输出契约，并在每次
Agent 调用时加载。

三个专业能力按照 Agent Skills 标准拆分：

```text
backend/skills/
├── detect-pcb-defects/SKILL.md
├── answer-pcb-questions/SKILL.md
└── generate-pcb-report/SKILL.md
```

运行时采用渐进式加载：主 Agent 只读取三个 Skill 的 `name` 和 `description`；选中
子 Agent 后才加载对应 `SKILL.md` 正文。`FileInstructionAdapter` 负责解析文件，
并通过 `InstructionPort` 注入编排器，因此文件系统仍与 Agent 核心解耦。

默认路径可以通过以下环境变量调整：

```dotenv
AGENT_INSTRUCTIONS_FILE=AGENTS.md
AGENT_SKILLS_DIR=skills
```

主要接口：

- `POST /api/v1/agent/chat`：统一 Agent 入口。请求字段为 `message`、可选
  `conversation_id` 和可选 `inspection_task_id`。
- `GET /api/v1/agent/conversations`：查询当前用户的对话。
- `GET /api/v1/agent/conversations/{id}/messages`：查询对话消息。
- `POST /api/v1/reports`：不经过对话，直接按日期范围生成历史检查 PDF。
- `GET /api/v1/reports/{id}/download`：下载已生成的 PDF。

如需让 Agent 检测新图片，先使用 `POST /api/v1/inspection-tasks` 上传图片，再把返回的
任务 ID 作为 `inspection_task_id` 传给 `/agent/chat`。
