# 获客系统后端

## 环境要求
- Python 3.12+
- FastAPI
- OpenClaw

## 安装依赖
```bash
pip install fastapi uvicorn python-dotenv httpx
```

## 配置
1. 复制 `.env.example` 为 `.env`
2. 设置 `MCISAAS_API_KEY`

## 运行
```bash
# 启动后端
uvicorn app.main:app --reload --port 8000

# 启动 OpenClaw Gateway (另一个终端)
openclaw daemon start
```

## API 文档
- http://localhost:8000/docs
- http://localhost:8000/redoc

## 核心接口

### POST /api/chat
对话接口

```python
# 请求
{
    "merchant_id": "optional",
    "merchant_name": "海底捞",
    "location": "深圳·福田区",
    "category": "餐饮·火锅",
    "scores": {"heaven": 70, "hell": 27, "quality": 65},
    "message": "我想开新店需要资金"
}

# 响应
{
    "response": "...",
    "merchant_id": "..."
}
```

### GET /api/merchants
商户列表

### GET /api/merchants/{id}
商户详情