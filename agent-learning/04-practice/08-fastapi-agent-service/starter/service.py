"""08-fastapi-agent-service · starter（讲义 22）。填 # TODO。"""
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


class AgentLike(Protocol):
    def invoke(self, text: str) -> str: ...
    async def astream(self, text: str):
        yield


class EchoAgent:
    """默认桩。"""
    def invoke(self, text: str) -> str:
        return f"echo: {text}"

    async def astream(self, text: str):
        for tok in ["echo: ", text]:
            yield tok


class Settings(BaseModel):
    model: str = "stub-model"
    service_name: str = "agent-service"


def get_settings() -> Settings:
    return Settings()


def get_agent() -> AgentLike:
    return EchoAgent()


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


@asynccontextmanager
async def lifespan(app: FastAPI):
    """TODO(1): 启动时 app.state.ready=True，关闭时 False。"""
    yield


def create_app() -> FastAPI:
    app = FastAPI(lifespan=lifespan)

    # TODO(2): @app.middleware("http") —— 响应头加 X-Request-Id（有传入透传）与 X-Process-Time-Ms

    # TODO(3): @app.exception_handler(AgentError) —— 返回
    #   JSONResponse(status_code=exc.status_code, content={"error":{"type":"agent_error","message":...}})

    # TODO(4): GET /healthz —— Depends(get_settings) 注入，
    #          返回 {"status":"ok","ready":...,"service":settings.service_name,"model":settings.model}

    # TODO(5): POST /chat —— Depends(get_agent) 注入；
    #          用 await run_in_threadpool(agent.invoke, body.text)（同步调用会卡 event loop）
    #          包成 ChatOut；异常转 AgentError

    # TODO(6): POST /chat/stream —— SSE：yield f"data: {json.dumps({'token': tok})}\n\n"
    #          （JSON 编码防 token 内换行破坏帧）；结尾 yield "event: done\ndata: {}\n\n"

    return app


app = create_app()
