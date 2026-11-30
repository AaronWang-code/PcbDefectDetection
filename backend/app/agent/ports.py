from dataclasses import dataclass
from datetime import date
from typing import Protocol


@dataclass(frozen=True)
class AgentUserContext:
    """Infrastructure-neutral identity and authorization context."""

    user_id: int
    role_names: frozenset[str]
    permission_codes: frozenset[str]

    def has_permission(self, code: str) -> bool:
        return "super_admin" in self.role_names or code in self.permission_codes

    def can_access_owner(self, owner_id: int) -> bool:
        return owner_id == self.user_id or bool(
            self.role_names.intersection({"admin", "super_admin"})
        )


class DetectionPort(Protocol):
    async def detect(self, user: AgentUserContext, task_id: int | None) -> dict:
        """Run or read a YOLO inspection task and return a JSON-compatible result."""


class KnowledgePort(Protocol):
    async def search(
        self, user: AgentUserContext, query: str, top_k: int = 5
    ) -> dict:
        """Retrieve knowledge chunks for a PCB question."""


class ReportPort(Protocol):
    async def generate(
        self,
        user: AgentUserContext,
        title: str,
        date_from: date | None,
        date_to: date | None,
        limit: int,
    ) -> dict:
        """Generate a PDF from the user's historical inspection results."""


class InstructionPort(Protocol):
    def supervisor_context(self) -> str:
        """Return persistent AGENTS.md instructions plus Skill metadata."""

    def skill_context(self, skill_name: str) -> str:
        """Return the complete body of one activated SKILL.md."""
