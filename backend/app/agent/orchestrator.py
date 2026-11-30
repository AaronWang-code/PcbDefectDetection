import json
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import tool
from pydantic import BaseModel, Field

from app.agent.ports import (
    AgentUserContext,
    DetectionPort,
    InstructionPort,
    KnowledgePort,
    ReportPort,
)
from app.agent.prompts import (
    DETECTION_AGENT_PROMPT,
    KNOWLEDGE_AGENT_PROMPT,
    REPORT_AGENT_PROMPT,
    SUPERVISOR_SYSTEM_PROMPT,
)


SUPERVISOR_TOOL_NAMES = (
    "pcb_detection_agent",
    "knowledge_qa_agent",
    "history_report_agent",
)


class DetectionAgentInput(BaseModel):
    request: str = Field(description="用户关于 PCB 检测的原始请求")
    task_id: int | None = Field(default=None, description="需要执行 YOLO 检测的检查任务 ID")


class KnowledgeAgentInput(BaseModel):
    question: str = Field(description="需要依据 PCB 知识库回答的问题")


class ReportAgentInput(BaseModel):
    request: str = Field(description="用户对历史检查 PDF 报告的要求")
    date_from: date | None = Field(default=None, description="统计开始日期，格式 YYYY-MM-DD")
    date_to: date | None = Field(default=None, description="统计结束日期，格式 YYYY-MM-DD")
    limit: int = Field(default=200, ge=1, le=1000, description="最多纳入的历史检查任务数")


class YoloToolInput(BaseModel):
    task_id: int | None = Field(default=None, description="检查任务 ID")


class KnowledgeSearchInput(BaseModel):
    query: str = Field(description="知识库检索问题")
    top_k: int = Field(default=5, ge=1, le=10, description="返回的知识片段数量")


class GenerateReportInput(BaseModel):
    title: str = Field(default="PCB 历史检查报告", description="PDF 报告标题")
    date_from: date | None = Field(default=None, description="统计开始日期")
    date_to: date | None = Field(default=None, description="统计结束日期")
    limit: int = Field(default=200, ge=1, le=1000, description="最多纳入的历史任务数")


@dataclass
class AgentResult:
    content: str
    agent_name: str
    artifacts: list[dict] = field(default_factory=list)
    tool_events: list[dict] = field(default_factory=list)


class AgentOrchestrator:
    """One supervisor agent that exposes exactly three specialist agents as tools."""

    def __init__(
        self,
        user: AgentUserContext,
        model: Any,
        instruction_port: InstructionPort,
        detection_port: DetectionPort,
        knowledge_port: KnowledgePort,
        report_port: ReportPort,
    ):
        self.user = user
        self.model = model
        self.instruction_port = instruction_port
        self.detection_port = detection_port
        self.knowledge_port = knowledge_port
        self.report_port = report_port
        self.tool_events: list[dict] = []
        self.artifacts: list[dict] = []

    def _system_prompt(self, role_prompt: str, skill_name: str | None = None) -> str:
        parts = [self.instruction_port.supervisor_context()]
        if skill_name:
            parts.append(self.instruction_port.skill_context(skill_name))
        parts.append(f"# Runtime Role Prompt\n\n{role_prompt}")
        return "\n\n".join(parts)

    @staticmethod
    def _message_text(content) -> str:
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            parts = []
            for item in content:
                if isinstance(item, str):
                    parts.append(item)
                elif isinstance(item, dict) and item.get("type") == "text":
                    parts.append(str(item.get("text", "")))
            return "\n".join(part for part in parts if part)
        return str(content or "")

    async def _invoke_required_tools(
        self, system_prompt: str, tools: list, messages: list
    ) -> str:
        """Force at least one LangChain tool call before producing a final answer."""
        tool_map = {item.name: item for item in tools}
        model_with_tools = self.model.bind_tools(tools, tool_choice="required")
        decision = await model_with_tools.ainvoke(
            [SystemMessage(content=system_prompt), *messages]
        )
        if not decision.tool_calls:
            raise RuntimeError("模型未按要求调用工具")

        tool_messages = []
        for call in decision.tool_calls:
            selected = tool_map.get(call["name"])
            if selected is None:
                output = json.dumps(
                    {"success": False, "error": f"未知工具：{call['name']}"},
                    ensure_ascii=False,
                )
            else:
                try:
                    output = await selected.ainvoke(call.get("args", {}))
                except Exception as exc:
                    output = json.dumps(
                        {"success": False, "error": str(exc)}, ensure_ascii=False
                    )
            if not isinstance(output, str):
                output = json.dumps(output, ensure_ascii=False, default=str)
            tool_messages.append(
                ToolMessage(
                    content=output,
                    tool_call_id=call["id"],
                    name=call["name"],
                )
            )

        final_prompt = (
            system_prompt
            + "\n工具已经执行完毕。现在严格依据 ToolMessage 整理最终回答；"
            "不得虚构工具未返回的数据，也不要再次请求调用工具。"
        )
        final_response = await self.model.ainvoke(
            [SystemMessage(content=final_prompt), *messages, decision, *tool_messages]
        )
        return self._message_text(final_response.content)

    async def _invoke_child(self, system_prompt: str, tools: list, request: str) -> str:
        return await self._invoke_required_tools(
            system_prompt, tools, [HumanMessage(content=request)]
        )

    async def _run_detection_agent(self, request: str, task_id: int | None) -> str:
        captured: dict = {}

        @tool("run_yolo_detection", args_schema=YoloToolInput)
        async def run_yolo_detection(task_id: int | None) -> str:
            """调用项目 YOLO 模型检测指定检查任务，并返回真实检测结果 JSON。"""
            try:
                payload = await self.detection_port.detect(self.user, task_id)
            except Exception as exc:
                payload = {"success": False, "error": str(exc), "task_id": task_id}
            captured.update(payload)
            return json.dumps(payload, ensure_ascii=False, default=str)

        prompt = f"用户请求：{request}\n检查任务 ID：{task_id if task_id is not None else '未提供'}"
        answer = await self._invoke_child(
            self._system_prompt(DETECTION_AGENT_PROMPT, "detect-pcb-defects"),
            [run_yolo_detection],
            prompt,
        )
        self.artifacts.append({"type": "detection", **captured})
        return answer

    async def _run_knowledge_agent(self, question: str) -> str:
        captured: dict = {}

        @tool("search_pcb_knowledge", args_schema=KnowledgeSearchInput)
        async def search_pcb_knowledge(query: str, top_k: int = 5) -> str:
            """检索本地 PCB 知识库，返回相关原文、来源与检索分数。"""
            try:
                payload = await self.knowledge_port.search(self.user, query, top_k)
            except Exception as exc:
                payload = {"success": False, "query": query, "error": str(exc), "results": []}
            captured.update(payload)
            return json.dumps(payload, ensure_ascii=False, default=str)

        answer = await self._invoke_child(
            self._system_prompt(KNOWLEDGE_AGENT_PROMPT, "answer-pcb-questions"),
            [search_pcb_knowledge],
            question,
        )
        self.artifacts.append(
            {
                "type": "knowledge",
                "sources": sorted(
                    {item["source"] for item in captured.get("results", []) if item.get("source")}
                ),
            }
        )
        return answer

    async def _run_report_agent(
        self,
        request: str,
        date_from: date | None,
        date_to: date | None,
        limit: int,
    ) -> str:
        captured: dict = {}

        @tool("generate_history_pdf", args_schema=GenerateReportInput)
        async def generate_history_pdf(
            title: str = "PCB 历史检查报告",
            date_from: date | None = None,
            date_to: date | None = None,
            limit: int = 200,
        ) -> str:
            """查询当前用户的历史检查记录，生成并保存一份可下载的 PDF 报告。"""
            try:
                payload = await self.report_port.generate(
                    self.user, title, date_from, date_to, limit
                )
            except Exception as exc:
                payload = {"success": False, "error": str(exc)}
            captured.update(payload)
            return json.dumps(payload, ensure_ascii=False, default=str)

        prompt = (
            f"用户请求：{request}\n"
            f"统计开始日期：{date_from or '不限'}\n统计结束日期：{date_to or '不限'}\n"
            f"最多任务数：{limit}"
        )
        answer = await self._invoke_child(
            self._system_prompt(REPORT_AGENT_PROMPT, "generate-pcb-report"),
            [generate_history_pdf],
            prompt,
        )
        self.artifacts.append({"type": "report", **captured})
        return answer

    def _supervisor_tools(self, inspection_task_id: int | None):
        @tool("pcb_detection_agent", args_schema=DetectionAgentInput)
        async def pcb_detection_agent(request: str, task_id: int | None = None) -> str:
            """委派检测子 Agent 调用 YOLO。检测图片时必须使用此工具。"""
            resolved_task_id = task_id if task_id is not None else inspection_task_id
            answer = await self._run_detection_agent(request, resolved_task_id)
            self.tool_events.append(
                {"agent": "pcb_detection_agent", "task_id": resolved_task_id}
            )
            return answer

        @tool("knowledge_qa_agent", args_schema=KnowledgeAgentInput)
        async def knowledge_qa_agent(question: str) -> str:
            """委派知识库问答子 Agent。PCB 原理、原因和建议必须使用此工具。"""
            answer = await self._run_knowledge_agent(question)
            self.tool_events.append({"agent": "knowledge_qa_agent"})
            return answer

        @tool("history_report_agent", args_schema=ReportAgentInput)
        async def history_report_agent(
            request: str,
            date_from: date | None = None,
            date_to: date | None = None,
            limit: int = 200,
        ) -> str:
            """委派报告子 Agent，根据历史检查结果生成真实 PDF 文件。"""
            answer = await self._run_report_agent(request, date_from, date_to, limit)
            self.tool_events.append({"agent": "history_report_agent"})
            return answer

        return [pcb_detection_agent, knowledge_qa_agent, history_report_agent]

    async def invoke(
        self,
        message: str,
        history: list[dict] | None = None,
        inspection_task_id: int | None = None,
    ) -> AgentResult:
        messages = []
        for item in history or []:
            content = str(item.get("content", ""))
            if item.get("role") == "assistant":
                messages.append(AIMessage(content=content))
            elif item.get("role") == "user":
                messages.append(HumanMessage(content=content))
        context_message = message
        if inspection_task_id is not None:
            context_message += f"\n[系统上下文：本次请求绑定检查任务 ID={inspection_task_id}]"
        messages.append(HumanMessage(content=context_message))
        content = await self._invoke_required_tools(
            self._system_prompt(SUPERVISOR_SYSTEM_PROMPT),
            self._supervisor_tools(inspection_task_id),
            messages,
        )
        if not content and self.artifacts:
            content = json.dumps(self.artifacts[-1], ensure_ascii=False, default=str)
        agent_name = self.tool_events[-1]["agent"] if self.tool_events else "supervisor"
        return AgentResult(
            content=content,
            agent_name=agent_name,
            artifacts=self.artifacts,
            tool_events=self.tool_events,
        )
