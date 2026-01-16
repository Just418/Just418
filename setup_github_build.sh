#!/bin/bash
# GitHub Actions 自动化设置脚本
# 用于快速设置GitHub仓库并自动构建Windows exe

set -e

echo "======================================"
echo "GitHub Actions Windows EXE 自动构建"
echo "======================================"
echo ""

# 检查是否已初始化git仓库
if [ -d ".git" ]; then
    echo "✓ Git仓库已存在"
else
    echo "初始化Git仓库..."
    git init
    git add .
    git commit -m "Initial commit: ΔE*00 Evaluation Tool"
    echo "✓ Git仓库初始化完成"
fi

# 检查远程仓库
if git remote get-url origin > /dev/null 2>&1; then
    echo "✓ 远程仓库已配置: $(git remote get-url origin)"
else
    echo ""
    echo "请输入您的GitHub仓库地址 (例如: https://github.com/username/repo.git)"
    read -p "GitHub仓库URL: " REPO_URL

    if [ -n "$REPO_URL" ]; then
        git remote add origin "$REPO_URL"
        echo "✓ 远程仓库已添加"
    else
        echo "未配置远程仓库，请手动执行: git remote add origin <你的仓库地址>"
        exit 1
    fi
fi

echo ""
echo "======================================"
echo "步骤说明:"
echo "======================================"
echo ""
echo "1. 推送代码到GitHub:"
echo "   git push -u origin main"
echo ""
echo "2. 打开GitHub仓库页面"
echo ""
echo "3. 进入 Actions 标签页"
echo ""
echo "4. 点击 'Build Windows EXE' 工作流"
echo ""
echo "5. 点击 'Run workflow' 按钮"
echo ""
echo "6. 等待构建完成（约5-10分钟）"
echo ""
echo "7. 在构建结果中下载 DeltaE00_Evaluator_Windows.zip"
echo ""
echo "======================================"
echo ""
read -p "是否现在推送到GitHub? (y/n): " PUSH_NOW

if [ "$PUSH_NOW" = "y" ] || [ "$PUSH_NOW" = "Y" ]; then
    echo ""
    echo "推送代码到GitHub..."
    git push -u origin main || {
        echo ""
        echo "推送失败，请检查:"
        echo "1. GitHub仓库是否正确创建"
        echo "2. 是否有推送权限"
        echo "3. 网络连接是否正常"
        echo ""
        echo "手动推送命令:"
        echo "git push -u origin main"
    }
else
    echo ""
    echo "请稍后手动推送: git push -u origin main"
fi

echo ""
echo "======================================"
echo "设置完成！"
echo "======================================"
