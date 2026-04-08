"""
OpenClaw 中台管理API
"""
from fastapi import APIRouter, HTTPException
import subprocess
import json
import os
import httpx
from app.services.openclaw_service import get_current_model, CONFIG_FILE

router = APIRouter()

# mcisaas API Key
MCISAAS_API_KEY = os.getenv("MCISAAS_API_KEY", "sk-r73dFw8neEyxgA2PtW45R745yxmLwzBVc8vvISJHMVzQyJco")


@router.get("/status")
async def get_openclaw_status():
    """获取OpenClaw状态"""
    try:
        # 检查OpenClaw Gateway
        async with httpx.AsyncClient(timeout=5) as client:
            try:
                gateway_resp = await client.get("http://127.0.0.1:18789/health")
                gateway_ok = gateway_resp.status_code == 200
            except:
                gateway_ok = False

        # 获取OpenClaw CLI状态
        try:
            result = subprocess.run(
                ["openclaw", "status", "--json"],
                capture_output=True,
                text=True,
                timeout=10
            )
            if result.returncode == 0:
                cli_data = json.loads(result.stdout)
            else:
                cli_data = {"error": result.stderr}
        except:
            cli_data = {"error": "无法获取OpenClaw状态"}

        return {
            "status": "ok",
            "data": {
                "gateway": {
                    "mode": "local",
                    "port": "18789",
                    "connected": gateway_ok
                },
                "agents": cli_data.get("agents", [{"agentId": "main", "enabled": True}])
            }
        }

    except Exception as e:
        return {"status": "error", "error": str(e)}


@router.get("/models")
async def get_available_models():
    """获取mcisaas可用模型列表"""
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.get(
                "https://llm-api.mcisaas.com/v1/models",
                headers={"Authorization": f"Bearer {MCISAAS_API_KEY}"}
            )
            if response.status_code == 200:
                data = response.json()
                # 提取模型ID列表
                models = [m["id"] for m in data.get("data", [])]
                # 按厂商分类
                claude_models = [m for m in models if m.startswith("claude")]
                gpt_models = [m for m in models if m.startswith("gpt")]
                qwen_models = [m for m in models if m.startswith("qwen")]
                deepseek_models = [m for m in models if m.startswith("deepseek")]
                gemini_models = [m for m in models if m.startswith("gemini")]
                kimi_models = [m for m in models if m.startswith("kimi")]

                return {
                    "status": "ok",
                    "current_model": get_current_model(),
                    "models": {
                        "claude": claude_models,
                        "gpt": gpt_models,
                        "qwen": qwen_models,
                        "deepseek": deepseek_models,
                        "gemini": gemini_models,
                        "kimi": kimi_models
                    },
                    "all_models": models
                }
            else:
                return {"status": "error", "error": f"API返回: {response.status_code}"}
    except Exception as e:
        return {"status": "error", "error": str(e)}


@router.get("/model")
async def get_current_model_endpoint():
    """获取当前使用的模型"""
    return {"status": "ok", "model": get_current_model()}


@router.post("/model")
async def set_current_model(body: dict):
    """设置当前使用的模型"""
    model = body.get("model")
    if not model:
        return {"status": "error", "error": "未提供模型名称"}

    # 验证模型是否可用
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.get(
                "https://llm-api.mcisaas.com/v1/models",
                headers={"Authorization": f"Bearer {MCISAAS_API_KEY}"}
            )
            if response.status_code == 200:
                data = response.json()
                available = [m["id"] for m in data.get("data", [])]
                if model not in available:
                    return {"status": "error", "error": f"模型 {model} 不可用"}
    except:
        pass  # 如果验证失败仍然允许切换

    # 保存到配置文件
    config_dir = os.path.dirname(CONFIG_FILE)
    if not os.path.exists(config_dir):
        os.makedirs(config_dir, exist_ok=True)

    with open(CONFIG_FILE, 'w') as f:
        json.dump({"model": model}, f)

    return {"status": "ok", "model": model, "message": f"已切换到模型: {model}"}
    """获取OpenClaw状态"""
    try:
        result = subprocess.run(
            ["openclaw", "status", "--json"],
            capture_output=True,
            text=True,
            timeout=10
        )

        if result.returncode == 0:
            try:
                data = json.loads(result.stdout)
                return {"status": "ok", "data": data}
            except json.JSONDecodeError:
                # 解析非JSON输出
                return {"status": "ok", "raw_output": result.stdout}
        else:
            return {"status": "error", "error": result.stderr}

    except Exception as e:
        return {"status": "error", "error": str(e)}


@router.get("/sessions")
async def get_sessions():
    """获取活跃会话"""
    try:
        # 获取会话信息
        result = subprocess.run(
            ["openclaw", "sessions", "--json"],
            capture_output=True,
            text=True,
            timeout=10
        )

        if result.returncode == 0:
            try:
                data = json.loads(result.stdout)
                return {"status": "ok", "data": data}
            except json.JSONDecodeError:
                return {"status": "ok", "raw_output": result.stdout}
        else:
            # 如果没有sessions命令，返回基本信息
            return {"status": "ok", "data": {"message": "无法获取会话列表"}}

    except Exception as e:
        return {"status": "error", "error": str(e)}


@router.get("/config")
async def get_config():
    """获取OpenClaw配置"""
    try:
        result = subprocess.run(
            ["openclaw", "config", "get", "agents.defaults.model"],
            capture_output=True,
            text=True,
            timeout=10
        )

        if result.returncode == 0:
            return {"status": "ok", "model": result.stdout}
        else:
            return {"status": "error", "error": result.stderr}

    except Exception as e:
        return {"status": "error", "error": str(e)}


@router.post("/restart")
async def restart_openclaw():
    """重启OpenClaw服务"""
    try:
        result = subprocess.run(
            ["openclaw", "daemon", "restart"],
            capture_output=True,
            text=True,
            timeout=30
        )

        if result.returncode == 0:
            return {"status": "ok", "message": "OpenClaw已重启"}
        else:
            return {"status": "error", "error": result.stderr}

    except Exception as e:
        return {"status": "error", "error": str(e)}