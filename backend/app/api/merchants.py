"""
商户API
"""
from fastapi import APIRouter, Query, HTTPException
from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime

router = APIRouter()


# 模拟数据（后续替换为数据库）
MOCK_MERCHANTS = [
    {
        "id": "1",
        "name": "海底捞火锅（福田店）",
        "brand_name": "海底捞",
        "category": "餐饮·火锅",
        "location": "深圳·福田区",
        "address": "福田区XX商场4楼",
        "mall_name": "XX商场",
        "avg_price": 120,
        "rating": 4.8,
        "review_count": 2560,
        "scores": {"heaven": 85, "hell": 15, "quality": 90},
        "six_dimensional_code": "3Q38AAA→"
    },
    {
        "id": "2",
        "name": "瑞幸咖啡（南山店）",
        "brand_name": "瑞幸咖啡",
        "category": "餐饮·咖啡",
        "location": "深圳·南山区",
        "address": "南山区XX写字楼",
        "mall_name": "XX写字楼",
        "avg_price": 25,
        "rating": 4.5,
        "review_count": 890,
        "scores": {"heaven": 75, "hell": 20, "quality": 85},
        "six_dimensional_code": "3Q28BBB→"
    },
    {
        "id": "3",
        "name": "奈雪的茶（罗湖店）",
        "brand_name": "奈雪的茶",
        "category": "餐饮·茶饮",
        "location": "深圳·罗湖区",
        "address": "罗湖区XX商城",
        "mall_name": "XX商城",
        "avg_price": 35,
        "rating": 4.6,
        "review_count": 1200,
        "scores": {"heaven": 80, "hell": 18, "quality": 88},
        "six_dimensional_code": "3Q32AAB→"
    }
]


class MerchantDetail(BaseModel):
    """商户详情"""
    id: str
    name: str
    brand_name: Optional[str] = None
    category: Optional[str] = None
    location: Optional[str] = None
    address: Optional[str] = None
    mall_name: Optional[str] = None
    avg_price: Optional[float] = None
    rating: Optional[float] = None
    review_count: Optional[int] = None
    scores: Optional[dict] = None
    six_dimensional_code: Optional[str] = None


class MerchantListResponse(BaseModel):
    """商户列表响应"""
    total: int
    page: int
    page_size: int
    items: List[MerchantDetail]


@router.get("/merchants", response_model=MerchantListResponse)
async def get_merchants(
    city: Optional[str] = Query(None, description="城市"),
    category: Optional[str] = Query(None, description="业态"),
    keyword: Optional[str] = Query(None, description="关键词搜索"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量")
):
    """获取商户列表"""

    # 过滤
    merchants = MOCK_MERCHANTS.copy()

    if city:
        merchants = [m for m in merchants if city in m.get("location", "")]
    if category:
        merchants = [m for m in merchants if category in m.get("category", "")]
    if keyword:
        merchants = [m for m in merchants if keyword in m.get("name", "")]

    # 分页
    total = len(merchants)
    start = (page - 1) * page_size
    end = start + page_size
    items = merchants[start:end]

    return MerchantListResponse(
        total=total,
        page=page,
        page_size=page_size,
        items=items
    )


@router.get("/merchants/nearby")
async def get_nearby_merchants(
    lat: float = Query(..., description="纬度"),
    lng: float = Query(5, description="经度"),
    radius: float = Query(5, description="半径(公里)"),
    category: Optional[str] = Query(None, description="业态"),
    limit: int = Query(10, ge=1, le=50)
):
    """获取附近商户（模拟）"""
    return {
        "center": {"lat": lat, "lng": lng},
        "radius": radius,
        "merchants": MOCK_MERCHANTS[:limit]
    }


@router.get("/merchants/{merchant_id}", response_model=MerchantDetail)
async def get_merchant(merchant_id: str):
    """获取商户详情"""
    for m in MOCK_MERCHANTS:
        if m["id"] == merchant_id:
            return m
    raise HTTPException(detail="商户不存在", status_code=404)