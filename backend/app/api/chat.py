"""
对话API
"""
from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import Optional, List, Dict
from app.services.openclaw_service import OpenClawService, get_fallback_response
from app.services.database import save_conversation, create_lead, save_assessment
from app.services.memory import get_history_prompt
import asyncio
import json
import uuid

router = APIRouter()


class ChatRequest(BaseModel):
    """对话请求"""
    session_id: Optional[str] = None  # 新增：会话ID
    merchant_id: Optional[str] = None
    merchant_name: Optional[str] = None
    location: Optional[str] = None
    category: Optional[str] = None
    scores: Optional[Dict[str, int]] = None
    six_dimensional_code: Optional[str] = None
    message: str
    conversation_history: Optional[List[Dict]] = None
    collected_fields: Optional[Dict] = None  # 新增：已收集的字段


class ChatResponse(BaseModel):
    """对话响应"""
    response: str
    merchant_id: Optional[str] = None
    source: str = "openclaw"  # openclaw / fallback
    worker_id: Optional[str] = "main"  # 当前处理请求的worker
    session_id: Optional[str] = None  # 新增：会话ID


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest, app_request: Request):
    """
    对话接口

    1. 构建商户上下文prompt
    2. 调用OpenClaw（超时5秒）
    3. 超时则使用备用规则引擎
    """
    openclaw_service: OpenClawService = app_request.app.state.openclaw

    # 构建商户信息
    merchant_info = {
        "name": request.merchant_name,
        "location": request.location,
        "category": request.category,
        "scores": request.scores,
        "six_dimensional_code": request.six_dimensional_code
    }

    # 过滤空值
    merchant_info = {k: v for k, v in merchant_info.items() if v}

    # 已收集的字段（用于AI引导收集和生成方案）
    collected_fields = request.collected_fields or {}

    try:
        # 尝试调用OpenClaw（60秒超时）
        response = await asyncio.wait_for(
            openclaw_service.chat_with_merchant_context(
                message=request.message,
                merchant_info=merchant_info,
                conversation_history=request.conversation_history,
                collected_fields=collected_fields
            ),
            timeout=60  # 60秒超时，等待OpenClaw响应
        )

        return ChatResponse(
            response=response,
            merchant_id=request.merchant_id,
            source="openclaw",
            worker_id="openclaw-1"
        )

    except TimeoutError:
        # 超时使用备用方案
        print(f"⏰ 商户 {request.merchant_name} 对话超时，使用备用方案")
        fallback = await get_fallback_response(request.message, merchant_info)
        return ChatResponse(
            response=fallback,
            merchant_id=request.merchant_id,
            source="fallback",
            worker_id="fallback-rules"
        )

    except Exception as e:
        # 异常也使用备用方案
        print(f"❌ 商户 {request.merchant_name} 对话异常: {e}")
        fallback = await get_fallback_response(request.message, merchant_info)
        return ChatResponse(
            response=fallback,
            merchant_id=request.merchant_id,
            source="fallback",
            worker_id="fallback-rules"
        )


async def generate_chat_stream(openclaw_service: OpenClawService, request: ChatRequest):
    """生成流式对话响应"""
    # 构建商户信息
    merchant_info = {
        "name": request.merchant_name,
        "location": request.location,
        "category": request.category,
        "scores": request.scores,
        "six_dimensional_code": request.six_dimensional_code
    }
    merchant_info = {k: v for k, v in merchant_info.items() if v}
    collected_fields = request.collected_fields or {}

    # 生成会话ID
    session_id = request.session_id or str(uuid.uuid4())

    # 获取对话历史（记忆）
    history_prompt = get_history_prompt(session_id)

    source = "mcisaas"
    worker_id = "ai-1"

    try:
        # 调用AI获取完整响应（带历史上下文）
        response = await asyncio.wait_for(
            openclaw_service.chat_with_merchant_context(
                message=request.message,
                merchant_info=merchant_info,
                conversation_history=request.conversation_history,
                collected_fields=collected_fields,
                history_prompt=history_prompt  # 传递历史
            ),
            timeout=60
        )

    except TimeoutError:
        print(f"⏰ 商户 {request.merchant_name} 对话超时，使用备用方案")
        fallback = await get_fallback_response(request.message, merchant_info)
        response = fallback
        source = "fallback"
        worker_id = "fallback-rules"

    except Exception as e:
        print(f"❌ 商户 {request.merchant_name} 对话异常: {e}")
        fallback = await get_fallback_response(request.message, merchant_info)
        response = fallback
        source = "fallback"
        worker_id = "fallback-rules"
        import traceback
        print(traceback.format_exc())

    # 保存对话到数据库
    try:
        save_conversation(
            session_id=session_id,
            merchant_name=request.merchant_name,
            location=request.location,
            category=request.category,
            user_message=request.message,
            ai_response=response,
            source=source,
            worker_id=worker_id
        )
    except Exception as db_err:
        print(f"❌ 保存对话失败: {db_err}")

    # 流式输出每个字符
    for char in response:
        yield f"data: {json.dumps({'content': char, 'done': False})}\n\n"
        await asyncio.sleep(0.02)  # 20ms 延迟，模拟打字效果

    # 发送完成信号
    yield f"data: {json.dumps({'content': '', 'done': True, 'source': source, 'worker_id': worker_id, 'session_id': session_id})}\n\n"


@router.post("/chat/stream")
async def chat_stream(request: ChatRequest, app_request: Request):
    """
    流式对话接口 - SSE

    通过Server-Sent Events实现流式输出，逐字显示AI回复
    """
    openclaw_service: OpenClawService = app_request.app.state.openclaw

    return StreamingResponse(
        generate_chat_stream(openclaw_service, request),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        }
    )


@router.get("/quick-questions")
async def quick_questions():
    """获取快速提问列表"""
    return {
        "questions": [
            {"id": 1, "text": "融资需要什么条件？"},
            {"id": 2, "text": "利率/费用是多少？"},
            {"id": 3, "text": "多久能到账？"},
            {"id": 4, "text": "需要抵押吗？"},
            {"id": 5, "text": "还款方式是什么？"},
            {"id": 6, "text": "我的店能贷多少？"},
            {"id": 7, "text": "你们是什么公司？"},
            {"id": 8, "text": "和贷款有什么区别？"},
        ]
    }


class AssessmentRequest(BaseModel):
    """投资方案评估请求"""
    collected_fields: Dict
    merchant_name: Optional[str] = None
    location: Optional[str] = None
    category: Optional[str] = None


@router.post("/assessment")
async def generate_assessment(
    request: AssessmentRequest,
    app_request: Request
):
    """
    根据收集的字段生成初始投资方案
    """
    openclaw_service: OpenClawService = app_request.app.state.openclaw

    # 商户基础信息
    merchant_info = {
        "name": request.merchant_name,
        "location": request.location,
        "category": request.category
    }
    merchant_info = {k: v for k, v in merchant_info.items() if v}

    try:
        # 调用AI生成方案
        assessment = await openclaw_service.generate_assessment(
            collected_fields=request.collected_fields,
            merchant_info=merchant_info
        )

        # 保存线索到数据库
        store_name = request.collected_fields.get("store_name") or request.merchant_name
        financing_needs = request.collected_fields.get("funding_amount")
        if financing_needs:
            try:
                financing_needs = float(str(financing_needs).replace("万", "")) * 10000
            except:
                financing_needs = None

        lead_id = create_lead(
            merchant_name=store_name,
            financing_needs=financing_needs,
            financing_purpose=request.collected_fields.get("funding_purpose"),
            revenue_3m_avg=request.collected_fields.get("revenue_3m_avg"),
            revenue_trend=request.collected_fields.get("revenue_trend"),
            notes=f"资金用途: {request.collected_fields.get('funding_purpose', '待确认')}，来源: AI对话生成方案"
        )

        # 保存方案记录
        save_assessment(
            lead_id=lead_id,
            merchant_name=store_name,
            assessment_content=assessment,
            funding_amount=request.collected_fields.get("funding_amount"),
            dcr_rate=None,
            term=None
        )

        return {
            "status": "ok",
            "data": {
                "assessment": assessment,
                "lead_id": lead_id,
                "fields_summary": {
                    "store_name": request.collected_fields.get("store_name"),
                    "revenue_3m_avg": request.collected_fields.get("revenue_3m_avg"),
                    "funding_amount": request.collected_fields.get("funding_amount"),
                    "funding_purpose": request.collected_fields.get("funding_purpose")
                }
            }
        }

    except TimeoutError:
        return {
            "status": "error",
            "error": "AI生成方案超时，请稍后重试"
        }
    except Exception as e:
        return {
            "status": "error",
            "error": f"生成方案失败: {str(e)}"
        }