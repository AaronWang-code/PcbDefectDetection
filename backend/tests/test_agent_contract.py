import ast
from pathlib import Path

from app.agent.orchestrator import AgentOrchestrator, SUPERVISOR_TOOL_NAMES
from app.agent.ports import AgentUserContext
from app.api.agent import router


def test_supervisor_exposes_exactly_three_subagents():
    assert SUPERVISOR_TOOL_NAMES == (
        "pcb_detection_agent",
        "knowledge_qa_agent",
        "history_report_agent",
    )


def test_supervisor_runtime_tool_list_matches_contract():
    class UnusedPort:
        pass

    class NoInstructions:
        def supervisor_context(self):
            return ""

        def skill_context(self, skill_name):
            return skill_name

    port = UnusedPort()
    orchestrator = AgentOrchestrator(
        user=AgentUserContext(1, frozenset(), frozenset()),
        model=object(),
        instruction_port=NoInstructions(),
        detection_port=port,
        knowledge_port=port,
        report_port=port,
    )

    assert tuple(tool.name for tool in orchestrator._supervisor_tools(None)) == (
        "pcb_detection_agent",
        "knowledge_qa_agent",
        "history_report_agent",
    )


def test_agent_and_report_api_contract_routes_exist():
    routes = {(route.path, frozenset(route.methods or [])) for route in router.routes}
    assert ("/agent/chat", frozenset({"POST"})) in routes
    assert ("/agent/conversations", frozenset({"GET"})) in routes
    assert ("/agent/conversations/{conversation_id}/messages", frozenset({"GET"})) in routes
    assert ("/reports", frozenset({"POST"})) in routes
    assert ("/reports/{report_id}/download", frozenset({"GET"})) in routes


def test_orchestrator_has_no_infrastructure_imports():
    source_path = Path(__file__).parents[1] / "app" / "agent" / "orchestrator.py"
    tree = ast.parse(source_path.read_text(encoding="utf-8"))
    imports = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.add(node.module)

    forbidden_prefixes = (
        "sqlalchemy",
        "app.database",
        "app.entity",
        "app.services",
        "app.storage",
    )
    assert not any(name.startswith(forbidden_prefixes) for name in imports)


def test_orchestrator_enforces_tool_calls():
    source_path = Path(__file__).parents[1] / "app" / "agent" / "orchestrator.py"
    source = source_path.read_text(encoding="utf-8")
    assert 'tool_choice="required"' in source
