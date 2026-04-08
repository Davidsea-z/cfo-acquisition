"""
地理位置API - 百度地图
"""
import os
import httpx
from fastapi import APIRouter, Query

router = APIRouter()

BAIDU_AK = os.getenv("BAIDU_AK", "kFyRcwJp8PHph0Yl0CiF8LyBvzHdpgR3")


@router.get("/geocode")
async def reverse_geocode(lat: float = Query(...), lng: float = Query(...)):
    """逆地理编码 - 通过坐标获取地址"""
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.get(
                f"https://api.map.baidu.com/reverse_geocoding/v3/",
                params={
                    "ak": BAIDU_AK,
                    "location": f"{lat},{lng}",
                    "output": "json",
                    "extensions_poi": 0
                }
            )
            data = response.json()
            if data.get("status") == 0:
                result = data.get("result", {})
                ad = result.get("addressComponent", {})
                return {
                    "status": "ok",
                    "data": {
                        "city": ad.get("city", "").replace("市", ""),
                        "district": ad.get("district", ""),
                        "province": ad.get("province", ""),
                        "formatted": result.get("formatted_address", "")
                    }
                }
            return {"status": "error", "error": data.get("message", "请求失败")}
    except Exception as e:
        return {"status": "error", "error": str(e)}


@router.get("/nearby-poi")
async def get_nearby_poi(
    lat: float = Query(...),
    lng: float = Query(...),
    radius: int = Query(5000, description="搜索半径(米)"),
    user_type: str = Query("餐饮", description="用户类型：餐饮|酒店|零售|生活服务")
):
    """获取附近POI（根据用户类型推荐）"""
    # 根据用户类型设置查询关键词
    query_map = {
        "餐饮": "美食|餐厅|酒楼|食府|饭店|快餐|小吃|火锅|烧烤|咖啡|茶饮",
        "酒店": "酒店|宾馆|民宿|公寓|客栈|招待所|旅店",
        "零售": "超市|便利店|商场|店铺|专卖店|批发市场|商城",
        "生活服务": "美容|美发|洗衣|维修|健身房|网吧|沐足|棋牌|ktv",
    }
    # 扩大查询范围
    search_queries = query_map.get(user_type, query_map["餐饮"]).split("|")
    all_merchants = []

    try:
        async with httpx.AsyncClient(timeout=20) as client:
            # 对每个关键词都查询
            for q in search_queries:
                try:
                    response = await client.get(
                        "https://api.map.baidu.com/place/v2/search",
                        params={
                            "ak": BAIDU_AK,
                            "location": f"{lat},{lng}",
                            "radius": radius,
                            "query": q,
                            "output": "json",
                            "page_size": 20,
                            "page_num": 0
                        }
                    )
                    data = response.json()
                    if data.get("status") == 0:
                        results = data.get("results", [])
                        for item in results:
                            distance = item.get("detail_info", {}).get("distance", "")
                            all_merchants.append({
                                "name": item.get("name", ""),
                                "address": item.get("address", ""),
                                "type": q,
                                "distance": distance,
                            })
                except:
                    continue

            # 去重并按距离排序
            seen = set()
            unique_merchants = []
            for m in all_merchants:
                if m["name"] not in seen and m["name"]:
                    seen.add(m["name"])
                    unique_merchants.append(m)

            unique_merchants.sort(key=lambda x: int(x["distance"]) if x["distance"] and x["distance"].isdigit() else 99999)
            return {
                "status": "ok",
                "data": {
                    "user_type": user_type,
                    "merchants": unique_merchants[:10]
                }
            }
        return {"status": "error", "error": "查询失败"}
    except Exception as e:
        return {"status": "error", "error": str(e)}