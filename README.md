# 获客系统 Demo 启动脚本

## 前置要求
1. 安装 Python 3.12+
2. 安装 Node.js 18+
3. 安装 OpenClaw

## 快速启动

```bash
# 1. 启动 OpenClaw（终端1）
openclaw daemon start

# 2. 启动后端（终端2）
cd backend
pip install fastapi uvicorn python-dotenv httpx pydantic
uvicorn app.main:app --reload --port 8000

# 3. 启动前端（终端3）
cd frontend
npm install
npm run dev
```

## 访问
- 客户界面: http://localhost:3000
- 后台管理: http://localhost:3000/admin
- API文档: http://localhost:8000/docs

## 说明
- 当前使用模拟数据，后续需要接入真实数据库
- 对话优先使用 OpenClaw，超时自动切换到备用规则引擎
- OpenClaw 使用 mcisaas 云端 API