"""
本地商户数据服务
从大众点评CSV加载数据
"""
import os
import csv
import math
from typing import List, Dict, Optional
from functools import lru_cache

DATA_DIR = "/Users/jason/Documents/全国数据【新分类】"

# 缓存商户数据
_merchants_cache: Dict[str, List[Dict]] = {}


def load_merchants(city: str) -> List[Dict]:
    """加载城市商户数据"""
    global _merchants_cache

    if city in _merchants_cache:
        return _merchants_cache[city]

    file_path = os.path.join(DATA_DIR, f"{city}.csv")
    if not os.path.exists(file_path):
        return []

    merchants = []
    try:
        with open(file_path, 'r', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    lng = float(row.get('经度') or row.get('longitude', 0))
                    lat = float(row.get('纬度') or row.get('latitude', 0))
                    if lng and lat:  # 有效的经纬度
                        merchants.append({
                            'id': row.get('_id', ''),
                            'name': row.get('商家名字') or row.get('商家', ''),
                            'category': row.get('大类') or row.get('类型', ''),
                            'sub_category': row.get('中类', ''),
                            'location': f"{row.get('省份', '广东')}·{row.get('行政区', '')}",
                            'address': row.get('地址', ''),
                            'district': row.get('行政区', ''),
                            'lng': lng,
                            'lat': lat,
                            'rating': row.get('店铺评分', ''),
                            'review_count': row.get('评论数', ''),
                            'avg_price': row.get('平均消费', ''),
                            'mall': row.get('商圈', ''),
                        })
                except (ValueError, TypeError):
                    continue
    except Exception as e:
        print(f"加载{city}数据失败: {e}")

    _merchants_cache[city] = merchants
    return merchants


def calculate_distance(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """计算两点距离（公里）"""
    # 简化的Haversine公式
    R = 6371  # 地球半径
    d_lat = math.radians(lat2 - lat1)
    d_lng = math.radians(lng2 - lng1)
    a = math.sin(d_lat/2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(d_lng/2)**2
    c = 2 * math.asin(math.sqrt(a))
    return R * c


def get_nearby_merchants(city: str, lat: float, lng: float, radius: float = 5, limit: int = 10) -> List[Dict]:
    """获取附近商户"""
    merchants = load_merchants(city)

    # 计算距离并排序
    nearby = []
    for m in merchants:
        dist = calculate_distance(lat, lng, m['lat'], m['lng'])
        if dist <= radius:
            m['distance'] = round(dist, 1)
            nearby.append(m)

    # 按距离排序
    nearby.sort(key=lambda x: x['distance'])
    return nearby[:limit]


def get_district_merchants(city: str, district: str, limit: int = 10) -> List[Dict]:
    """获取指定区县的商户"""
    merchants = load_merchants(city)

    # 筛选区县
    district_merchants = [m for m in merchants if m.get('district') == district]
    return district_merchants[:limit]


if __name__ == "__main__":
    # 测试
    print(f"广州商户数: {len(load_merchants('广州'))}")
    print(f"深圳商户数: {len(load_merchants('深圳'))}")

    # 测试附近商户（白云区大致中心）
    nearby = get_nearby_merchants('广州', 23.19, 113.27, 3, 5)
    print(f"白云区附近3km商户: {len(nearby)}")
    for m in nearby[:3]:
        print(f"  {m['name']} - {m['distance']}km")