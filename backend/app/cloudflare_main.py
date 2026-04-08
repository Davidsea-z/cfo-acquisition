"""
Cloudflare Workers 适配器 - 将FastAPI转换为Workers handler
"""
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import os
import json

# Workers环境变量
ENV = os.getenv("ENV", "production")
MCISAAS_API_KEY = os.getenv("MCISAAS_API_KEY", "")

# 创建FastAPI应用
app = FastAPI(
    title="滴灌通获客系统API",
    description="CFO融资获客系统后端服务",
    version="1.0.0"
)

# 配置CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 延迟导入，避免循环依赖
chat_router = None
merchants_router = None
leads_router = None
geocode_router = None
local_router = None

openclaw_service = None

def init_routers():
    """延迟初始化路由和服务"""
    global chat_router, merchants_router, le ads_router, geocode_router, local_router, openclaw_service

    from app.services.openclaw_service import OpenClawService
    from app.api import chat, merchants, leads, openclaw_admin, geocode, local

    openclaw_service = OpenClawService(api_key=MCISAAS_API_KEY)

    app.include_router(chat.router, prefix="/api", tags=["对话"])
    app.include_router(merchants.router, prefix="/api", tags=["商户"])
    app.include_router(leads.router, prefix="/api", tags=["线索"])
    app.include_router(openclaw_admin.router, prefix="/api/openclaw", tags=["OpenClaw中台"])
    app.include_router(geocode.router, prefix="/api", tags=["地理"])
    app.include_router(local.router, prefix="/api", tags=["本地资讯"])

@app.on_event("startup")
async def startup():
    init_routers()

@app.get("/")
async def root():
    return {
        "status": "ok",
        "service": "滴灌通获客系统",
        "version": "1.0.0"
    }

@app.get("/health")
async def health():
    oc_status = "connected" if openclaw_service and openclaw_service.is_connected() else "disconnected"
    return {
        "status": "healthy",
        "openclaw": oc_status
    }


# Cloudflare Workers handler
async def on_fetch(request, env):
    """Workers入口点"""
    from fastapi.requests import Request as FastAPIRequest
    from fastapi.responses import Response

    # 初始化路由（首次请求时）
    if chat_router is None:
        init_routers()

    # 获取path和method
    path = request.url.path
    method = request.method

    # 构建ASGI兼容的scope
    scope = {
        "type": "http",
        "method": method,
        "path": path,
        "query_string": request.url.query.encode() if request.url.query else b"",
        "headers": [(k.lower(), v) for k, v in request.headers.items()],
        "server": ("127.0.0.1", 8000),
        "client": ("127.0.0.1", 8000),
    }

    # 创建接收响应体的回调
    body = b""
    async for chunk in request.body:
        body += chunk

    # 处理请求
    from fastapi.testclient import TestClient
    # 由于无法直接使用TestClient，我们需要手动调用

    # 简单实现：直接返回
    try:
        # 尝试匹配路由
        for route in app.routes:
            if hasattr(route, 'path') and route.path == path:
                # 找到路由
                if method == "GET":
                    # 处理GET请求
                    if path == "/" or path == "":
                        return Response(json.dumps({"status": "ok", "service": "滴灌通获客系统", "version": "1.0.0"}), media_type="application/json")
                    elif path == "/health":
                        return Response(json.dumps({"status": "healthy"}), media_type="application/json")
                elif method == "POST":
                    # 处理POST请求
                    pass
    except Exception as e:
        return Response(json.dumps({"error": str(e)}), status_code=500, media_type="application/json")

    return Response(json.dumps({"error": "Not Found", "path": path}), status_code=404, media_type="application/json")


# 导出app供本地开发
if __name__ == "__main__":
    import uvicorn
    init_routers()
    uvicorn.run(app, host="0.0.0.0", port=8000)