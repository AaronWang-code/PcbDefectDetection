from langchain_openai import ChatOpenAI

from app.config.settings import settings


class AgentConfigurationError(RuntimeError):
    """Raised when the LLM required by an agent has not been configured."""


def create_chat_model() -> ChatOpenAI:
    if not settings.openai_api_key:
        raise AgentConfigurationError(
            "Agent 未配置：请在 backend/.env 中设置 OPENAI_API_KEY"
        )
    options = {}
    if settings.openai_base_url.rstrip("/").lower() == "https://api.deepseek.com":
        # DeepSeek enables thinking by default; Chat Completions rejects
        # tool_choice="required" in thinking mode.
        options["extra_body"] = {"thinking": {"type": "disabled"}}
    return ChatOpenAI(
        model=settings.openai_chat_model,
        api_key=settings.openai_api_key,
        base_url=settings.openai_base_url,
        temperature=settings.agent_temperature,
        timeout=60,
        max_retries=2,
        **options,
    )


def message_text(content) -> str:
    """Normalize LangChain message content to plain text."""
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
