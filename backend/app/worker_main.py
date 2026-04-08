"""
Cloudflare Workers Python - 简化版后端
不使用FastAPI，直接使用Workers原生API
"""
import os
import json
import asyncio

# Workers运行时导入
from cloudflare import Response, StreamingResponse

# 环境变量
MCISAAS_API_KEY = os.getenv("MCISAAS_API_KEY", "sk-r73dFw8neEyxgA2PtW45R745yxmLwzBVc8vvISJHMVzQyJco")
ENV = os.getenv("ENV", "production")

# 简单的内存存储
conversations = {}


async def fetch_json(url: str, data: dict, headers: dict, timeout: int = 60):
    """简化的HTTP请求"""
    import httpx
    async with httpx.AsyncClient(timeout=timeout) as client:
        response = await client.post(url, json=data, headers=headers)
        return response.json()


async def chat_with_ai(message: str, merchant_info: dict = None, conversation_history: list = None) -> str:
    """调用mcisaas API"""
    # 构建prompt
    system_prompt = """你是滴灌通的融资顾问，专门帮助小微企业主了解滴灌通的投资合作模式。

滴灌通投资特点：
1. 每日营业流水的约定比例分成
2. 投资款一次性到账，无需偿还
3. 合同期2-4年，合同期内持续分成
4. 不占股份，不参与经营管理

请用专业但亲切的语气回答用户问题，引导他们了解融资方案。"""

    # 构建消息
    messages = [{"role": "system", "content": system_prompt}]

    # 添加历史
    if conversation_history:
        messages.extend(conversation_history[-10:])

    # 添加商户信息
    if merchant_info:
        context = f"\n\n当前商户信息：{json.dumps(merchant_info, ensure_ascii=False)}"
        messages[0]["content"] += context

    messages.append({"role": "user", "content": message})

    try:
        result = await fetch_json(
            "https://llm-api.mcisaas.com/v1/chat/completions",
            {
                "model": "claude-sonnet-4-6",
                "messages": messages,
                "max_tokens": 1000,
                "temperature": 0.7
            },
            {
                "Authorization": f"Bearer {MCISAAS_API_KEY}",
                "Content-Type": "application/json"
            }
        )

        if "choices" in result and len(result["choices"]) > 0:
            return result["choices"][0]["message"]["content"]
        else:
            return "抱歉，请稍后重试"
    except Exception as e:
        print(f"AI调用失败: {e}")
        return "抱歉，服务暂时不可用，请稍后重试"


async def on_fetch(request, env):
    """Workers入口点"""
    from urllib.parse import urlparse
    parsed = urlparse(request.url)
    path = parsed.path  # 只取路径部分
    query = parsed.query
    method = request.method
    headers = dict(request.headers)

    # 读取body
    body = b""
    if request.body:
        async for chunk in request.body:
            body += chunk

    # CORS头
    cors_headers = {
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
        "Access-Control-Allow-Headers": "Content-Type, Authorization",
    }

    # 处理OPTIONS预检
    if method == "OPTIONS":
        return Response(None, headers=cors_headers)

    # 路由处理
    try:
        # 健康检查
        if path == "/" or path == "":
            return Response(
                json.dumps({"status": "ok", "service": "滴灌通获客系统", "version": "1.0.0"}),
                headers={**cors_headers, "Content-Type": "application/json"}
            )

        if path == "/health":
            return Response(
                json.dumps({"status": "healthy"}),
                headers={**cors_headers, "Content-Type": "application/json"}
            )

        # 对话API
        if path == "/api/chat" and method == "POST":
            data = json.loads(body) if body else {}
            message = data.get("message", "")
            merchant_info = data.get("merchant_info", {})
            conversation_history = data.get("conversation_history", [])

            # 生成回复
            response = await chat_with_ai(
                message=message,
                merchant_info=merchant_info,
                conversation_history=conversation_history
            )

            return Response(
                json.dumps({
                    "response": response,
                    "source": "mcisaas",
                    "worker_id": "cfo-ai-1"
                }, ensure_ascii=False),
                headers={**cors_headers, "Content-Type": "application/json"}
            )

        # 流式对话
        if path == "/api/chat/stream" and method == "POST":
            data = json.loads(body) if body else {}
            message = data.get("message", "")

            # 使用SSE
            async def generate():
                response = await chat_with_ai(message=message)
                yield f"data: {json.dumps({'content': response, 'done': True})}\n\n"

            return StreamingResponse(
                generate(),
                media_type="text/event-stream",
                headers={**cors_headers, "X-Accel-Buffering": "no"}
            )

        # 商户列表（模拟数据）
        if path == "/api/merchants" and method == "GET":
            merchants = [
                {"id": "1", "name": "粤菜馆", "category": "餐饮", "location": "广州天河"},
                {"id": "2", "name": "奶茶店", "category": "饮品", "location": "广州天河"},
            ]
            return Response(
                json.dumps({"status": "ok", "data": merchants}),
                headers={**cors_headers, "Content-Type": "application/json"}
            )

        # 线索列表（模拟数据）
        if path == "/api/leads" and method == "GET":
            return Response(
                json.dumps({"status": "ok", "data": [], "total": 0}),
                headers={**cors_headers, "Content-Type": "application/json"}
            )

        # 404
        return Response(
            json.dumps({"error": "Not Found", "path": path}),
            status=404,
            headers={**cors_headers, "Content-Type": "application/json"}
        )

    except Exception as e:
        print(f"Error: {e}")
        return Response(
            json.dumps({"error": str(e)}),
            status=500,
            headers={**cors_headers, "Content-Type": "application/json"}
        )