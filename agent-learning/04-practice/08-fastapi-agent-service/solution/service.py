# 先自己写完再看
"""08-fastapi-agent-service：把 agent 包成 HTTP 服务（讲义 22）。

POST /chat（JSON）、POST /chat/stream（SSE）、Depends 注入 settings+agent、
中间件加 request-id/timing、lifespan 初始化、自定义异常处理、/healthz。
"""
from __future__ import annotations

import time
import uuid
from contextlib import asynccontextmanager
from typing import Protocol

import json

from fastapi import Depends, FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel


# ---------- agent 协议：测试可注入假实现 ----------

class AgentLike(Protocol):
    def invoke(self, text: str) -> str: ...
    async def astream(self, text: str):
        yield  # async generator of tokens


class EchoAgent:
    """默认桩：不接 LLM 也能跑通服务骨架。"""
    def invoke(self, text: str) -> str:
        return f"echo: {text}"

    async def astream(self, text: str):
        for tok in ["echo: ", text]:
            yield tok


# ---------- settings / 依赖 ----------

class Settings(BaseModel):
    model: str = "stub-model"
    service_name: str = "agent-service"


def get_settings() -> Settings:
    return Settings()


def get_agent() -> AgentLike:
    return EchoAgent()


# ---------- schemas ----------

class ChatIn(BaseModel):
    text: str
    session_id: str = "default"


class ChatOut(BaseModel):
    reply: str
    session_id: str


class AgentError(Exception):
    def __init__(self, message: str, status_code: int = 502):
        self.message = message
        self.status_code = status_code


# ---------- app ----------

@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.ready = True          # 模拟启动时加载资源
    yield
    app.state.ready = False


def create_app() -> FastAPI:
    app = FastAPI(lifespan=lifespan)

    @app.middleware("http")
    async def add_request_meta(request: Request, call_next):
        t0 = time.perf_counter()
        resp = await call_next(request)
        resp.headers["X-Request-Id"] = request.headers.get("X-Request-Id", str(uuid.uuid4()))
        resp.headers["X-Process-Time-Ms"] = f"{(time.perf_counter() - t0) * 1000:.1f}"
        return resp

    @app.exception_handler(AgentError)
    async def agent_error_handler(request: Request, exc: AgentError):
        return JSONResponse(status_code=exc.status_code,
                            content={"error": {"type": "agent_error",
                                               "message": exc.message}})

    @app.get("/healthz")
    async def healthz(settings: Settings = Depends(get_settings)):
        return {"status": "ok", "ready": getattr(app.state, "ready", False),
                "service": settings.service_name, "model": settings.model}

    @app.post("/chat", response_model=ChatOut)
    async def chat(body: ChatIn,
                   agent: AgentLike = Depends(get_agent)):
        try:
            # agent.invoke 是同步调用（真实 LLM 会阻塞数秒）——
            # async 路由里直接调会卡死整个 event loop，必须放线程池
            reply = await run_in_threadpool(agent.invoke, body.text)
        except Exception as e:
            raise AgentError(f"agent failed: {e}")
        return ChatOut(reply=reply, session_id=body.session_id)

    @app.post("/chat/stream")
    async def chat_stream(body: ChatIn,
                          agent: AgentLike = Depends(get_agent)):
        async def gen():
            try:
                async for token in agent.astream(body.text):
                    # JSON 编码负载——token 内含换行也不会破坏 SSE 行结构
                    yield f"data: {json.dumps({'token': token}, ensure_ascii=False)}\n\n"
            except Exception as e:
                yield f"data: {json.dumps({'error': str(e)}, ensure_ascii=False)}\n\n"
            yield "event: done\ndata: {}\n\n"
        return StreamingResponse(gen(), media_type="text/event-stream")

    return app


app = create_app()
