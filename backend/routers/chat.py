from fastapi import APIRouter, Depends

from ai import rag_service
from backend.deps import get_current_user
from backend.schemas import ChatRequest, ChatResponse

router = APIRouter(tags=["chat"], dependencies=[Depends(get_current_user)])


@router.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest):
    return rag_service.answer_question(req.question, req.ciks, req.sections, req.top_k)
