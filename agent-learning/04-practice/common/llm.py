"""LLM 客户端工厂：读 .env / 环境变量，返回 OpenAI 兼容客户端或 LangChain Chat 模型。

任何 OpenAI-compatible 端点（DeepSeek / Qwen / Moonshot / Ollama …）都可用：
    OPENAI_API_KEY / OPENAI_BASE_URL / MODEL
"""
import os

# 练习目录下自动加载 .env（不依赖 python-dotenv）
def load_env(path: str | None = None) -> None:
    import pathlib
    env_path = pathlib.Path(path or pathlib.Path(__file__).resolve().parent.parent / ".env")
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())


def get_openai_client():
    """返回 openai.OpenAI 客户端（读 OPENAI_API_KEY/OPENAI_BASE_URL）。"""
    load_env()
    from openai import OpenAI
    kwargs = {"api_key": os.environ.get("OPENAI_API_KEY", "sk-local")}
    base = os.environ.get("OPENAI_BASE_URL")
    if base:
        kwargs["base_url"] = base
    return OpenAI(**kwargs)


def get_model_name() -> str:
    load_env()
    return os.environ.get("MODEL", "gpt-4o-mini")


def get_chat_model(**kw):
    """返回 LangChain ChatOpenAI（OpenAI-compatible base_url 同样支持）。"""
    load_env()
    from langchain_openai import ChatOpenAI
    base = os.environ.get("OPENAI_BASE_URL")
    params = {"model": get_model_name(), "api_key": os.environ.get("OPENAI_API_KEY", "sk-local")}
    if base:
        params["base_url"] = base
    params.update(kw)
    return ChatOpenAI(**params)
