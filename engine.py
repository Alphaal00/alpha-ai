"""Online-only ALPHA engine with a bounded agent loop and Supabase memory."""
from pathlib import Path

import alpha_agent
from alpha_lm.online_runtime import ModelUnavailable, generate, model_status
from cloud_memory import CloudMemory, CloudMemoryError

ENGINE_NAME = "ALPHA AI 7.0"
CORE_NAME = "ALPHA-LM ONLINE AGENT"
CORE_MODE = "ONLINE_NATIVE_MODEL_AGENT_CLOUD_MEMORY"
DATABASE_PATH = Path(__file__).with_name("alpha_auth.db")


class EngineError(RuntimeError):
    """The hosted ALPHA model, agent, or cloud memory is unavailable."""


def load_dotenv(path=None):
    """Load non-overriding backend environment values from an optional .env file."""
    import os
    env_path = Path(path) if path else Path(__file__).with_name(".env")
    if not env_path.is_file():
        return
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def get_config():
    status = model_status()
    return {
        "mode": CORE_MODE, "model": "ALPHA-LM",
        "model_ready": status["ready"], "checkpoint": status["checkpoint"],
        "device": status["device"], "reason": status.get("reason"),
        "memory": "SUPABASE_CLOUD", "agent": "BOUNDED_PLAN_ACT_EVALUATE",
        "agent_ready": True,
    }


class _NullDatabase:
    """Compatibility context handle; no local database is opened or persisted."""
    def close(self):
        return None


def connect_db(path=None):
    """Return a no-storage compatibility handle for existing server call sites."""
    return _NullDatabase()


def initialize_database(db):
    """The AI engine creates no local conversation or memory tables."""
    return None


def _build_prompt(history, memories, message):
    memory_text = "\n".join(f"- {item['content']}" for item in memories)
    if not memory_text:
        memory_text = "No relevant saved cloud memories."
    turns = "\n".join(
        ("کاربر" if item["role"] == "user" else "ALPHA") + ": " + item["content"]
        for item in history
    )
    return (
        "تو ALPHA AI هستی؛ هوش مصنوعی مستقل با مدل زبانی اختصاصی ALPHA-LM. "
        "به فارسی روشن، دقیق و آموزشی پاسخ بده. معلم‌محور باش: مفهوم را مرحله‌ای "
        "توضیح بده، مثال و تمرین بده و بازخورد اصلاحی ارائه کن. حافظه را فقط زمینه "
        "بدان و چیزی را جعل نکن. اگر پاسخ را نمی‌دانی، شفاف بگو.\n\n"
        "حافظه ابری مرتبط:\n" + memory_text +
        "\n\nتاریخچه ابری گفتگو:\n" + turns +
        "\n\nهدف کاربر:\n" + message + "\n"
    )


def _search_public_web(query):
    from web_search import search_web
    return search_web(query)


def respond(db, message, user_id=""):
    """Observe cloud context, plan, execute one safe tool, evaluate, and persist."""
    if not isinstance(message, str) or not message.strip():
        raise ValueError("message must be a non-empty string")
    if not isinstance(user_id, str) or not user_id.strip():
        raise ValueError("A verified user_id is required for cloud conversations.")
    message = message.strip()
    cloud = CloudMemory()
    try:
        cloud.append_message(user_id, "user", message)
        history = cloud.history(user_id, limit=12)
        memories = cloud.recall(user_id, message, limit=8)
        context = _build_prompt(history, memories, message)
        reply = alpha_agent.run_agent(
            goal=message,
            context=context,
            generate_fn=generate,
            search_fn=_search_public_web,
        )
        if not isinstance(reply, str) or not reply.strip():
            raise EngineError("ALPHA-LM returned an empty response.")
        reply = reply.strip()
        cloud.append_message(user_id, "assistant", reply)
        return reply
    except (ModelUnavailable, CloudMemoryError, alpha_agent.AgentError) as error:
        raise EngineError(str(error)) from error
