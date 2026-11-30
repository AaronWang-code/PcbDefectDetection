from app.agent.adapters import (
    FileInstructionAdapter,
    LangChainKnowledgeAdapter,
    PdfHistoryReportAdapter,
    YoloDetectionAdapter,
)
from app.agent.orchestrator import AgentOrchestrator
from app.agent.ports import AgentUserContext
from app.config.settings import settings
from app.entity.models import User
from app.services.llm import create_chat_model


def user_context(user: User) -> AgentUserContext:
    return AgentUserContext(
        user_id=user.id,
        role_names=frozenset(role.name for role in user.roles),
        permission_codes=frozenset(
            permission.code for role in user.roles for permission in role.permissions
        ),
    )


def create_orchestrator(user: User) -> AgentOrchestrator:
    """Application composition root for the three infrastructure adapters."""
    return AgentOrchestrator(
        user=user_context(user),
        model=create_chat_model(),
        instruction_port=FileInstructionAdapter(
            settings.agent_instructions_path, settings.agent_skills_path
        ),
        detection_port=YoloDetectionAdapter(),
        knowledge_port=LangChainKnowledgeAdapter(),
        report_port=PdfHistoryReportAdapter(),
    )
