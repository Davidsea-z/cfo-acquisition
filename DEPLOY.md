# 部署按钮 - 滴灌通获客系统后端

由于无法自动安装 GitHub CLI，请手动创建仓库：

## 步骤 1: 创建 GitHub 仓库

在浏览器中访问 https://github.com/new 并创建名为 `cfo-acquisition` 的仓库（不要勾选 README）。

## 步骤 2: 推送代码

在终端运行以下命令：

```bash
cd "/Users/jason/Documents/MBA/09-OpenClaw 配置/01-工作区/cfo-acquisition"

git init
git add .
git commit -m "init"

# 替换 YOUR_USERNAME 为你的 GitHub 用户名
git remote add origin https://github.com/YOUR_USERNAME/cfo-acquisition.git
git branch -M main
git push -u origin main
```

## 步骤 3: 部署到 Railway

1. 打开 https://railway.app/new
2. 选择 "Deploy from GitHub repo"
3. 选择 `cfo-acquisition` 仓库
4. Root Directory 填写 `backend`
5. 点击 Deploy

## 步骤 4: 配置环境变量

在 Railway 项目设置中添加：
- `MCISAAS_API_KEY`: 你的API Key

---

**前端已部署完成**: https://cfo-acquisition.pages.dev

**你需要做的**:
1. 创建 GitHub 仓库
2. 推送代码
3. Railway 部署

完成后告诉我，我帮你在前端配置后端地址。