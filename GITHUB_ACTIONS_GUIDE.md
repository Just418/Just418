# GitHub Actions 自动构建 Windows EXE 指南

## 快速开始（推荐）

### 步骤1：运行自动化脚本

```bash
cd /home/just/Desktop/aihdr_evaluation_system/Tools
./setup_github_build.sh
```

脚本会引导您完成设置。

---

### 步骤2：手动设置（备选方案）

#### 2.1 初始化Git仓库

```bash
cd /home/just/Desktop/aihdr_evaluation_system/Tools
git init
```

#### 2.2 创建 .gitignore

```bash
cat > .gitignore << 'EOF'
# Python
__pycache__/
*.pyc
*.pyo
*.pyd

# PyInstaller
build/
dist/
*.spec

# 临时文件
*.log
*.tmp

# IDE
.vscode/
.idea/

# 系统
.DS_Store
Thumbs.db

# 评估结果
evaluation_results/
*.xlsx
EOF
```

#### 2.3 提交代码

```bash
git add .
git commit -m "Add ΔE*00 evaluation tool with GitHub Actions"
```

#### 2.4 推送到GitHub

```bash
# 添加远程仓库（替换为你的仓库地址）
git remote add origin https://github.com/你的用户名/你的仓库名.git

# 推送代码
git push -u origin main
```

---

### 步骤3：触发GitHub Actions构建

1. 打开GitHub仓库页面
2. 点击 **Actions** 标签
3. 选择 **Build Windows EXE** 工作流
4. 点击 **Run workflow** 按钮
5. 选择分支（main）并运行

---

### 步骤4：下载构建结果

构建完成后（约5-10分钟）：

1. 在Actions页面点击成功的构建任务
2. 滚动到底部找到 **Artifacts** 部分
3. 下载 **DeltaE00_Evaluator_Windows.zip**
4. 解压后获得：
   - `DeltaE00_Evaluator.exe` - GUI版本
   - `delta_e_2000_evaluator_cli.exe` - 命令行版本

---

## 本地下载脚本

构建完成后，可以使用以下脚本自动下载到本地：

```bash
#!/bin/bash
# download_build.sh

REPO="你的用户名/仓库名"
RUN_ID=$(gh run list --repo $REPO --workflow=build.yml --limit 1 --json databaseId --jq '.[0].databaseId')

if [ -n "$RUN_ID" ]; then
    echo "下载构建 #$RUN_ID ..."
    gh run download $RUN_ID --repo $REPO --name DeltaE00_Evaluator_Windows
    echo "✓ 下载完成"
else
    echo "未找到构建"
fi
```

需要安装GitHub CLI: `sudo apt install gh` 并登录 `gh auth login`

---

## GitHub仓库创建流程

### 方式1：GitHub网页创建

1. 访问 https://github.com/new
2. 填写仓库名（如：delta-e-2000-evaluator）
3. 选择 Public 或 Private
4. 点击 **Create repository**
5. 复制仓库URL并用于上面的推送命令

### 方式2：GitHub CLI创建

```bash
# 安装GitHub CLI
sudo apt install gh

# 登录
gh auth login

# 创建仓库
gh repo create delta-e-2000-evaluator --public --source=. --remote=origin --push
```

---

## 工作流配置说明

`.github/workflows/build.yml` 配置说明：

- **触发条件**: 推送带有 `v*` 标签时，或手动触发
- **运行环境**: Windows-latest
- **Python版本**: 3.9
- **输出**: 自动上传构建的exe文件到Artifacts

---

## 常见问题

### Q: 构建失败怎么办？
A: 检查Actions日志，查看具体错误信息。常见原因：
- Python版本不兼容
- 依赖包安装失败
- 打包参数错误

### Q: 如何修改触发条件？
A: 编辑 `.github/workflows/build.yml`，修改 `on` 部分：

```yaml
on:
  push:
    branches: [ main ]  # 每次推送main分支都构建
  pull_request:
    branches: [ main ]
  workflow_dispatch:  # 支持手动触发
```

### Q: 构建需要多长时间？
A: 通常5-10分钟，取决于：
- GitHub Actions排队时间
- 网络速度
- PyInstaller打包时间

### Q: exe文件很大怎么办？
A: PyInstaller打包的文件通常100-300MB，这是正常的。可以通过以下方式优化：
- 使用虚拟环境只安装必需依赖
- 使用 `--exclude-module` 排除不需要的模块

---

## 自动发布到GitHub Releases

修改 `.github/workflows/build.yml`，添加自动发布功能：

```yaml
- name: Create Release
  if: startsWith(github.ref, 'refs/tags/')
  uses: softprops/action-gh-release@v1
  with:
    files: Tools/dist/*.exe
  env:
    GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
```

使用方法：
```bash
git tag v1.0.0
git push origin v1.0.0
```

---

## 总结

1. 运行 `./setup_github_build.sh` 自动设置
2. 或手动执行git命令
3. 在GitHub Actions页面手动触发构建
4. 下载并使用生成的exe文件
