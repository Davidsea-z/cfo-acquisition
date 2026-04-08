"""
获客系统 - 主应用
"""
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import os

from app.api import chat, merchants, leads, openclaw_admin, geocode, local
from app.services.openclaw_service import OpenClawService

# 全局OpenClaw服务
openclaw_service: OpenClawService = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    global openclaw_service

    # 启动时初始化（使用正确的API Key）
    api_key = os.getenv("MCISAAS_API_KEY", "sk-r73dFw8neEyxgA2PtW45R745yxmLwzBVc8vvISJHMVzQyJco")

    openclaw_service = OpenClawService(api_key=api_key)
    app.state.openclaw = openclaw_service

    print("✅ 获客系统后端启动")
    print(f"   OpenClaw Gateway: {os.getenv('OPENCLAW_HOST', '127.0.0.1')}:{os.getenv('OPENCLAW_PORT', '18789')}")
    print(f"   使用模型: {openclaw_service.api_key[:15] if openclaw_service.api_key else 'None'}...")

    yield

    # 关闭时清理
    print("❌ 获客系统后端关闭")


# 创建FastAPI应用
app = FastAPI(
    title="滴灌通获客系统API",
    description="CFO融资获客系统后端服务",
    version="1.0.0",
    lifespan=lifespan
)

# 配置CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 生产环境应限制具体域名
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(chat.router, prefix="/api", tags=["对话"])
app.include_router(merchants.router, prefix="/api", tags=["商户"])
app.include_router(leads.router, prefix="/api", tags=["线索"])
app.include_router(openclaw_admin.router, prefix="/api/openclaw", tags=["OpenClaw中台"])
app.include_router(geocode.router, prefix="/api", tags=["地理"])
app.include_router(local.router, prefix="/api", tags=["本地资讯"])


@app.get("/")
async def root():
    """健康检查"""
    return {
        "status": "ok",
        "service": "滴灌通获客系统",
        "version": "1.0.0"
    }


@app.get("/health")
async def health():
    """详细健康检查"""
    oc_status = "connected" if openclaw_service and openclaw_service.is_connected() else "disconnected"

    return {
        "status": "healthy",
        "openclaw": oc_status
    }


if __name__ == "__main__":
    from cloudflare import Cloudflare
    cf = Cloudflare()
    # 本地开发用uvicorn
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
else:
    # Cloudflare Workers - 导出ASGI应用
    app = app  # FastAPI app已经是ASGI应用