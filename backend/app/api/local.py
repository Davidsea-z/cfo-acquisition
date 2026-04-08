"""
本地资讯和商户API
"""
from fastapi import APIRouter, Query
from app.services.merchant_data import get_nearby_merchants, get_district_merchants

router = APIRouter()

# 模拟本地资讯数据
LOCAL_NEWS = {
    "白云区": [
        "白云万达广场客流增长12%",
        "白云区餐饮新规解读",
        "嘉禾望岗商圈升级改造",
    ],
    "天河区": [
        "天河城租金上涨5%",
        "珠江新城白领消费趋势",
        "天河路商圈夜间经济",
    ],
    "福田区": [
        "福田区XX商场客流增长15%",
        "深圳餐饮营收增长8%",
        "福田CBD企业融资需求上升",
    ],
    "南山区": [
        "南山科技园企业融资活跃",
        "深圳湾万象城客流增长",
        "南山区餐饮品牌创新",
    ],
    "海珠区": [
        "广州塔商圈游客增长",
        "海珠区旧改项目进展",
        "江南西商圈餐饮复苏",
    ],
    "番禺区": [
        "万博商圈发展迅速",
        "长隆旅游区客流恢复",
        "番禺餐饮投资热度上升",
    ],
    "默认": [
        "餐饮行业融资案例分享",
        "小微企业税收优惠政策",
        "餐饮供应链金融方案",
    ]
}

INDUSTRY_NEWS = {
    "白云区": [
        "白云区餐饮行业分析报告",
        "社区餐饮经营之道",
        "白云区小微融资政策",
    ],
    "天河区": [
        "天河区高端餐饮趋势",
        "写字楼餐饮经营策略",
        "天河区商业地产动态",
    ],
    "福田区": [
        "餐饮行业融资案例分享",
        "小微企业税收优惠政策",
        "餐饮供应链金融方案",
    ],
    "默认": [
        "餐饮行业融资案例分享",
        "小微企业税收优惠政策",
        "餐饮供应链金融方案",
    ]
}


@router.get("/local-news")
async def get_local_news(district: str = ""):
    """获取本地资讯"""
    # 匹配区县
    news = LOCAL_NEWS.get(district, LOCAL_NEWS["默认"])
    industry = INDUSTRY_NEWS.get(district, INDUSTRY_NEWS["默认"])

    return {
        "status": "ok",
        "data": {
            "location": district,
            "local_news": news,
            "industry_news": industry
        }
    }


@router.get("/local-merchants")
async def get_local_merchants(
    district: str = "",
    city: str = "广州"
):
    """获取本地商户推荐（基于大众点评数据）"""
    # 从CSV获取区县商户
    merchants = get_district_merchants(city, district, 10)
    return {"status": "ok", "data": merchants}


@router.get("/nearby-merchants")
async def get_nearby(
    lat: float = Query(...),
    lng: float = Query(...),
    radius: float = Query(5, description="半径公里"),
    limit: int = Query(10, ge=1, le=50),
    city: str = "广州"
):
    """获取附近商户（基于坐标）"""
    # 判断城市
    if lng > 113.9:  # 深圳
        city = "深圳"

    merchants = get_nearby_merchants(city, lat, lng, radius, limit)
    return {"status": "ok", "data": merchants}