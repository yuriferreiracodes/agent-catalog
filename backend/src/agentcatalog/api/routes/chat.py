"""The chat agent: a new chat is a fresh agent that knows only the catalog."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from agentcatalog.agent.chat import ChatBusy, ChatService, ChatView, view
from agentcatalog.api.deps import get_chat_llm, get_chats
from agentcatalog.catalog.repository import NotFound
from agentcatalog.llm import ChatLLM

router = APIRouter(prefix="/api/chats", tags=["chat"])
Service = Annotated[ChatService, Depends(get_chats)]


def _llm(llm: Annotated[ChatLLM | None, Depends(get_chat_llm)]) -> ChatLLM:
    if llm is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "the chat agent needs an LLM: set OPENAI_API_KEY")
    return llm


LLMDep = Annotated[ChatLLM, Depends(_llm)]


class StartChat(BaseModel):
    product: str = Field(min_length=1, max_length=100)


class Message(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


class Confirm(BaseModel):
    approve: bool


def _errors(exc: Exception) -> HTTPException:
    if isinstance(exc, NotFound):
        return HTTPException(status.HTTP_404_NOT_FOUND, str(exc))
    return HTTPException(status.HTTP_409_CONFLICT, str(exc))


@router.post("", status_code=status.HTTP_201_CREATED)
async def start_chat(body: StartChat, service: Service, llm: LLMDep) -> ChatView:
    try:
        return await service.start(body.product, llm)
    except NotFound as exc:
        raise _errors(exc) from None


@router.get("/{chat_id}")
async def get_chat(chat_id: str, service: Service) -> ChatView:
    try:
        return view(await service.get(chat_id))
    except NotFound as exc:
        raise _errors(exc) from None


@router.post("/{chat_id}/messages")
async def send_message(chat_id: str, body: Message, service: Service, llm: LLMDep) -> ChatView:
    """Runs the agent until it answers or waits for approval (can take a while)."""
    try:
        return await service.send(chat_id, body.text, llm)
    except (NotFound, ChatBusy) as exc:
        raise _errors(exc) from None


@router.post("/{chat_id}/confirm")
async def confirm(chat_id: str, body: Confirm, service: Service, llm: LLMDep) -> ChatView:
    """Approve or decline the actions that change data; the agent then goes on."""
    try:
        return await service.confirm(chat_id, body.approve, llm)
    except (NotFound, ChatBusy, ValueError) as exc:
        raise _errors(exc) from None
