from pathlib import Path

import pytest

from app.agent.adapters import FileInstructionAdapter
from app.agent.orchestrator import AgentOrchestrator
from app.agent.ports import AgentUserContext


BACKEND_ROOT = Path(__file__).parents[1]


def instruction_adapter():
    return FileInstructionAdapter(
        BACKEND_ROOT / "AGENTS.md", BACKEND_ROOT / "skills"
    )


def test_agents_md_and_skill_metadata_are_loaded_for_supervisor():
    context = instruction_adapter().supervisor_context()

    assert "PCBGuard Agent Requirements" in context
    assert "detect-pcb-defects" in context
    assert "answer-pcb-questions" in context
    assert "generate-pcb-report" in context
    assert "# Detect PCB Defects" not in context


@pytest.mark.parametrize(
    ("skill_name", "heading"),
    [
        ("detect-pcb-defects", "# Detect PCB Defects"),
        ("answer-pcb-questions", "# Answer PCB Questions"),
        ("generate-pcb-report", "# Generate a PCB Inspection Report"),
    ],
)
def test_full_skill_body_is_loaded_only_when_activated(skill_name, heading):
    context = instruction_adapter().skill_context(skill_name)

    assert f"# Activated Skill: {skill_name}" in context
    assert heading in context


def test_unknown_skill_is_rejected():
    with pytest.raises(KeyError, match="未知 Skill"):
        instruction_adapter().skill_context("unknown-skill")


def test_orchestrator_composes_agents_md_and_only_selected_skill():
    class UnusedPort:
        pass

    adapter = instruction_adapter()
    orchestrator = AgentOrchestrator(
        user=AgentUserContext(1, frozenset(), frozenset()),
        model=object(),
        instruction_port=adapter,
        detection_port=UnusedPort(),
        knowledge_port=UnusedPort(),
        report_port=UnusedPort(),
    )

    prompt = orchestrator._system_prompt("runtime role", "answer-pcb-questions")

    assert "PCBGuard Agent Requirements" in prompt
    assert "# Answer PCB Questions" in prompt
    assert "# Detect PCB Defects" not in prompt
    assert "runtime role" in prompt
