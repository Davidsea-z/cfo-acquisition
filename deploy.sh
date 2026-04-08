#!/bin/bash
# 部署脚本 - 需要手动执行

echo "=== 滴灌通获客系统部署 ==="
echo ""
echo "1. 创建 GitHub 仓库：https://github.com/new"
echo "   仓库名: cfo-acquisition"
echo "   不要勾选 Add a README file"
echo ""
echo "2. 运行以下命令推送代码："
echo ""
echo "cd \"/Users/jason/Documents/MBA/09-OpenClaw 配置/01-工作区/cfo-acquisition\""
echo ""
echo "git init"
echo "git add ."
echo 'git commit -m "init"'
echo "git remote add origin https://github.com/YOUR_GITHUB_USERNAME/cfo-acquisition.git"
echo "git branch -M main"
echo "git push -u origin main"
echo ""
echo "3. 访问 https://railway.app/new 选择 Deploy from GitHub"
echo ""
echo "4. 前端已部署: https://cfo-acquisition.pages.dev"