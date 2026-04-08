"""
线索API - 使用SQLite数据库
"""
from fastapi import APIRouter, Query
from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime, date
from enum import Enum
from app.services.database import (
    get_leads as db_get_leads,
    create_lead as db_create_lead,
    update_lead as db_update_lead,
    get_assessments as db_get_assessments
)

router = APIRouter()


class LeadStatus(str, Enum):
    """线索状态"""
    NEW = "new"           # 新建
    CONTACTING = "contacting"  # 联系中
    QUALIFIED = "qualified"    # 意向
    CONVERTED = "converted"    #成交
    LOST = "lost"         # 流失


class LeadCreate(BaseModel):
    """创建线索"""
    merchant_id: Optional[str] = None
    merchant_name: str
    financing_needs: Optional[float] = None
    financing_purpose: Optional[str] = None
    revenue_3m_avg: Optional[str] = None
    revenue_trend: Optional[str] = None
    notes: Optional[str] = None
    assigned_to: Optional[str] = None


class LeadUpdate(BaseModel):
    """更新线索"""
    status: Optional[LeadStatus] = None
    financing_needs: Optional[float] = None
    financing_purpose: Optional[str] = None
    revenue_3m_avg: Optional[str] = None
    revenue_trend: Optional[str] = None
    assigned_to: Optional[str] = None
    next_followup: Optional[date] = None
    notes: Optional[str] = None


class LeadDetail(BaseModel):
    """线索详情"""
    id: int
    merchant_id: Optional[str]
    merchant_name: str
    status: str
    financing_needs: Optional[float]
    financing_purpose: Optional[str]
    revenue_3m_avg: Optional[str]
    revenue_trend: Optional[str]
    notes: Optional[str]
    assigned_to: Optional[str]
    source: Optional[str]
    created_at: str
    updated_at: Optional[str]


class LeadListResponse(BaseModel):
    """线索列表响应"""
    total: int
    items: List[LeadDetail]


@router.get("/leads", response_model=LeadListResponse)
async def get_leads(
    status: Optional[str] = Query(None, description="状态过滤"),
    assigned_to: Optional[str] = Query(None, description="分配给"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100)
):
    """获取线索列表"""
    leads = db_get_leads(status=status, assigned_to=assigned_to, limit=page_size)

    # 转换为LeadDetail格式
    items = []
    for lead in leads:
        items.append(LeadDetail(
            id=lead["id"],
            merchant_id=lead.get("merchant_id"),
            merchant_name=lead["merchant_name"],
            status=lead.get("status", "new"),
            financing_needs=lead.get("financing_needs"),
            financing_purpose=lead.get("financing_purpose"),
            revenue_3m_avg=lead.get("revenue_3m_avg"),
            revenue_trend=lead.get("revenue_trend"),
            notes=lead.get("notes"),
            assigned_to=lead.get("assigned_to"),
            source=lead.get("source"),
            created_at=lead.get("created_at", ""),
            updated_at=lead.get("updated_at")
        ))

    return LeadListResponse(total=len(items), items=items)


@router.post("/leads", response_model=LeadDetail)
async def create_lead(lead: LeadCreate):
    """创建线索"""
    lead_id = db_create_lead(
        merchant_id=lead.merchant_id,
        merchant_name=lead.merchant_name,
        financing_needs=lead.financing_needs,
        financing_purpose=lead.financing_purpose,
        revenue_3m_avg=lead.revenue_3m_avg,
        revenue_trend=lead.revenue_trend,
        notes=lead.notes,
        source="manual"
    )
    return LeadDetail(
        id=lead_id,
        merchant_id=lead.merchant_id,
        merchant_name=lead.merchant_name,
        status="new",
        financing_needs=lead.financing_needs,
        financing_purpose=lead.financing_purpose,
        revenue_3m_avg=lead.revenue_3m_avg,
        revenue_trend=lead.revenue_trend,
        notes=lead.notes,
        assigned_to=lead.assigned_to,
        source="manual",
        created_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        updated_at=None
    )


@router.put("/leads/{lead_id}", response_model=LeadDetail)
async def update_lead(lead_id: int, update: LeadUpdate):
    """更新线索"""
    update_data = {}
    if update.status is not None:
        update_data["status"] = update.status.value
    if update.financing_needs is not None:
        update_data["financing_needs"] = update.financing_needs
    if update.financing_purpose is not None:
        update_data["financing_purpose"] = update.financing_purpose
    if update.revenue_3m_avg is not None:
        update_data["revenue_3m_avg"] = update.revenue_3m_avg
    if update.revenue_trend is not None:
        update_data["revenue_trend"] = update.revenue_trend
    if update.assigned_to is not None:
        update_data["assigned_to"] = update.assigned_to
    if update.next_followup is not None:
        update_data["next_followup"] = update.next_followup.strftime("%Y-%m-%d")
    if update.notes is not None:
        update_data["notes"] = update.notes

    success = db_update_lead(lead_id, **update_data)
    if not success:
        return {"error": "线索不存在"}

    # 获取更新后的线索
    leads = db_get_leads(limit=1)
    lead = next((l for l in leads if l["id"] == lead_id), None)
    if lead:
        return LeadDetail(**lead)
    return {"error": "线索不存在"}


@router.get("/leads/stats")
async def get_leads_stats():
    """线索统计"""
    all_leads = db_get_leads(limit=1000)
    stats = {
        "total": len(all_leads),
        "by_status": {},
    }
    for lead in all_leads:
        status = lead.get("status", "new")
        stats["by_status"][status] = stats["by_status"].get(status, 0) + 1
    return stats


@router.get("/assessments")
async def get_assessments(lead_id: int = None, limit: int = 50):
    """获取投资方案列表"""
    assessments = db_get_assessments(lead_id=lead_id, limit=limit)
    return {
        "total": len(assessments),
        "items": assessments
    }


@router.get("/conversations")
async def get_conversations(session_id: str = None, limit: int = 100):
    """获取对话记录"""
    from app.services.database import get_conversations as db_get_conversations
    conversations = db_get_conversations(session_id=session_id, limit=limit)
    return {
        "total": len(conversations),
        "items": conversations
    }