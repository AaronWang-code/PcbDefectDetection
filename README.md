# PCB 缺陷检测系统

基于 **RT-DETR + AKConv** 的 PCB 缺陷检测系统。上传电路板图片后，可以查看缺陷位置、类别和置信度。项目还集成了 LangChain 智能体、RAG 知识问答和 PDF 检测报告。

[快速启动](#快速启动) · [智能助手与模型-api](#智能助手与模型-api) · [rt-detr-检测模型](#rt-detr-检测模型) · [常用后端-api](#常用后端-api)

## 主要功能

| 功能 | 说明 |
| --- | --- |
| PCB 缺陷检测 | 支持上传单张 JPEG、PNG 或 WebP 图片，异步执行检测并保存原图、标注图、缺陷裁剪图和检测记录。 |
| 检测历史与报告 | 查询历史任务和缺陷明细，按时间范围生成可下载的 PDF 报告。 |
| 智能助手 | 主 Agent 根据请求调用检测分析、知识问答或历史报告子 Agent，使用对应业务工具取得结果。 |
| PCB 知识库 | 从本地资料检索 PCB 缺陷、成因、排查与维修等相关内容，生成带来源的回答。 |

前端使用 Vue 3、Vite 和 Element Plus，后端使用 FastAPI 和 SQLAlchemy。本地启动使用 SQLite 保存业务数据，并将图片写入本地目录。

## 快速启动

以下命令适用于 Windows PowerShell。准备 Git（含 Git LFS）、Python 3.11 和 Node.js 22 或 24。本地模式使用 SQLite 和文件系统，无需 Docker。

### 1. 安装依赖并创建配置

```powershell
git lfs install
git clone https://github.com/AaronWang-code/PcbDefectDetection.git
cd PcbDefectDetection
Copy-Item .\backend\.env.example .\backend\.env
py -3.11 -m venv .\backend\.venv
.\backend\.venv\Scripts\python.exe -m pip install -r .\backend\requirements-local.txt
npm.cmd --prefix .\frontend ci
```

已有 `backend/.env` 时，保留现有文件，直接编辑即可。如果系统没有 `py` 命令，确认 `python --version` 指向 Python 3.11 后，可用 `python -m venv .\backend\.venv` 创建环境。

在 `backend/.env` 中更新以下配置。启动前请替换 JWT 密钥和初始管理员密码示例。

```dotenv
DATABASE_URL=sqlite:///./pcbguard.db
STORAGE_BACKEND=local
LOCAL_STORAGE_DIR=storage
JWT_SECRET_KEY=replace-with-your-own-long-random-secret
INITIAL_ADMIN_USERNAME=admin
INITIAL_ADMIN_EMAIL=admin@pcbguard.local
INITIAL_ADMIN_PASSWORD=ReplaceWithYourOwnPassword123
KNOWLEDGE_USE_EMBEDDINGS=false
```

### 2. 启动服务

在仓库根目录运行：

```powershell
.\start-local.ps1
```

| 入口 | 地址 |
| --- | --- |
| Web 页面 | [http://127.0.0.1:3000/](http://127.0.0.1:3000/) |
| API 文档（Swagger UI） | [http://127.0.0.1:8888/docs](http://127.0.0.1:8888/docs) |
| 后端健康检查 | [http://127.0.0.1:8888/api/v1/health](http://127.0.0.1:8888/api/v1/health) |

首次启动会创建数据库表，初始化角色、检测场景、模型版本和管理员账号。使用 `INITIAL_ADMIN_USERNAME` 和自己设置的密码登录。已有账号的密码通过个人中心修改。

停止服务时运行 `.\stop-local.ps1`。如果再次启动时提示端口已占用，先检查 Web 页面是否已经可以访问。需要重启项目时，先停止再启动。启动日志位于 `backend/tmp/`。

完成以上步骤即可启动 Web 服务。使用「智能助手」需要配置下文的模型 API，运行图片检测需要按下文安装 RT-DETR 推理依赖。

## 智能助手与模型 API

### 配置对话模型

申请 DeepSeek API Key，在本机的 `backend/.env` 中填写以下配置。项目通过 LangChain 的 OpenAI 兼容客户端调用 DeepSeek，所以配置项沿用 `OPENAI_` 前缀。参考 [DeepSeek API 平台](https://platform.deepseek.com/) 和 [DeepSeek 模型文档](https://api-docs.deepseek.com/quick_start/pricing/)。

```dotenv
OPENAI_API_KEY=your-deepseek-api-key
OPENAI_BASE_URL=https://api.deepseek.com
OPENAI_CHAT_MODEL=deepseek-flash
KNOWLEDGE_USE_EMBEDDINGS=false
```

替换示例 Key 后，运行 `.\stop-local.ps1` 和 `.\start-local.ps1` 让配置生效。登录后进入「智能助手」，可以先问「PCB 开路通常有哪些成因？」。如果聊天接口返回 `502`，检查后端日志、API Key 和网络连接。上游返回 `401` 时，请检查所填 Key 是否有效且来自配置的服务商。

也可以填写其他 OpenAI 兼容服务的地址、Key 和模型名。所选模型需要支持 Chat Completions 工具调用和 `tool_choice="required"`。DeepSeek 示例采用本地关键词检索，知识库检索无需调用 Embeddings API。

### 智能体如何工作

主 Agent 负责识别用户意图，并通过 LangChain 工具调用将任务交给三个子 Agent。规则和各能力的提示词位于 [backend/AGENTS.md](backend/AGENTS.md) 和 [backend/skills/](backend/skills/)。

| 子 Agent | 调用的业务能力 |
| --- | --- |
| 检测分析 | 按任务 ID 读取或执行检测，汇总缺陷类别、置信度、检测框和任务状态。图片请先在「检测中心」上传并创建任务，聊天附件目前用于本地预览。 |
| 知识问答 | 对 PCB 术语、缺陷成因或处理方法检索知识库，依据检索片段作答并标出来源。 |
| 历史报告 | 查询当前用户的检测历史，按日期范围生成包含统计和代表性图片的 PDF 报告。 |

### RAG 知识库如何实现

把资料放进 [backend/knowledge/](backend/knowledge/) 即可。知识服务递归读取 Markdown、TXT 和可提取文本的 PDF，保留文件名等来源信息，再使用 LangChain 将内容切成约 800 字符的片段，相邻片段重叠 120 字符。仓库内附有 [PCB 缺陷知识示例](backend/knowledge/pcb-defects.md)。

本地模式使用中英文关键词、中文字符组合和缺陷别名为片段打分，取前几个结果交给智能体，再由对话模型根据片段生成带来源的回答。如果服务商同时提供兼容的 Embeddings 接口，可设置 `KNOWLEDGE_USE_EMBEDDINGS=true` 和 `OPENAI_EMBEDDING_MODEL`，用 LangChain 的内存向量索引做相似度检索。向量建索引或查询失败时会回退到关键词检索。

## RT-DETR 检测模型

项目使用引入 AKConv 的改进版 RT-DETR 进行 PCB 缺陷目标检测。后端在独立 Python 进程中加载项目定制的 `ultralytics` 代码和训练权重，识别缺孔、鼠咬、开路、短路、毛刺和多余铜六类缺陷。检测接口也支持切换到 YOLO11L，前提是另行提供其源码、权重和依赖。

仓库的 [rt-detr/](rt-detr/) 包含定制源码、训练脚本、数据集和训练权重。权重和数据集图片通过 Git LFS 下载。如果克隆时没有下载这些文件，在仓库根目录运行 `git lfs pull`。

```text
PcbDefectDetection/
├── backend/
├── frontend/
└── rt-detr/
    ├── dataset/
    ├── ultralytics/
    ├── requirements.txt
    └── runs/train/rtdetr-AKConv/weights/best.pt
```

为 RT-DETR 准备独立的 Python 推理环境。下面的 Windows 示例沿用本地验证过的 PyTorch、torchvision、NumPy、OpenCV 和 timm 版本。如果需要 CUDA 加速，请根据设备在该环境中安装匹配的 PyTorch 和 torchvision 构建。

```powershell
py -3.11 -m venv .\backend\.model-venv
.\backend\.model-venv\Scripts\python.exe -m pip install -r .\rt-detr\requirements.txt `
    torch==2.5.1 torchvision==0.20.1 numpy==1.26.1 opencv-python==4.10.0.84
.\backend\.model-venv\Scripts\python.exe -m pip install timm==1.0.11 einops efficientnet-pytorch dill PyWavelets
```

在 `backend/.env` 中指定权重和推理解释器。相对路径以 `backend/` 为基准，也可以写绝对路径。

```dotenv
MODEL_RTDETR_WEIGHTS=../rt-detr/runs/train/rtdetr-AKConv/weights/best.pt
MODEL_RTDETR_PYTHON=.model-venv/Scripts/python.exe
```

重启后，从「检测中心」选择 **RT-DETR PCB**，可以从 [test_pictures/](test_pictures/) 选一张 PCB 图片试跑。`/api/v1/health` 中的 `models.rtdetr` 用于确认是否找到权重文件。推理失败时，在任务详情查看 `failure_reason`，并核对定制源码、权重和解释器依赖。

## 常用后端 API

接口统一使用 `/api/v1` 前缀。检测、聊天和报告接口需登录，可使用登录返回的 Bearer Token，或在浏览器中使用登录 Cookie。

| 方法 | 路径 | 用途 |
| --- | --- | --- |
| GET | `/api/v1/health` | 检查后端和模型权重状态 |
| POST | `/api/v1/auth/login` | 登录 |
| POST | `/api/v1/inspection-tasks` | 上传图片并创建检测任务 |
| GET | `/api/v1/inspection-tasks/{task_id}/results` | 获取标注图和检测结果 |
| GET | `/api/v1/inspection-tasks/{task_id}/defects` | 获取缺陷列表 |
| POST | `/api/v1/agent/chat` | 向智能助手发送消息 |
| POST | `/api/v1/reports` | 创建历史检测报告 |
| GET | `/api/v1/reports/{report_id}/download` | 下载 PDF 报告 |

## 目录结构

| 目录或文件 | 内容 |
| --- | --- |
| [backend/](backend/) | FastAPI 接口、检测任务、智能体、知识库和报告生成 |
| [frontend/](frontend/) | Vue 3 页面与 API 客户端 |
| [rt-detr/](rt-detr/) | RT-DETR 定制源码、数据集和权重 |
| [test_pictures/](test_pictures/) | 检测试用图片 |
| [start-local.ps1](start-local.ps1) / [stop-local.ps1](stop-local.ps1) | Windows 启停脚本 |
| [backend/.env.example](backend/.env.example) | 可提交的配置模板 |

实际的 API Key 和 JWT 密钥保存在本机的 `backend/.env`。Git 忽略该文件、本机数据库、用户上传的图片和虚拟环境。
