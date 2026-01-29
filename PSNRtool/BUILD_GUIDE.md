# PSNR 工具编译成 Windows exe 操作指南

## 方式一：使用 GitHub Actions 自动构建（推荐）

### 前提条件
- 已有 GitHub 账户
- 已创建 GitHub 仓库

### 步骤

#### 1. 创建 GitHub 仓库

在你的 GitHub 上创建一个新仓库，例如：`PSNR-Tools`

#### 2. 上传文件到 GitHub

将以下文件上传到 GitHub 仓库根目录：

**必需文件：**
- `psnr_evaluator.py`
- `psnr_gui.py`
- `requirements.txt`
- `build.yml` (放在 `.github/workflows/` 目录下)

**目录结构：**
```
PSNR-Tools/
├── psnr_evaluator.py
├── psnr_gui.py
├── requirements.txt
└── .github/
    └── workflows/
        └── build.yml
```

**上传方法：**

**方式 A：通过 GitHub 网页界面**
1. 访问你的 GitHub 仓库页面
2. 点击 "Add file" → "Upload files"
3. 依次上传文件
4. 对于 `.github/workflows/build.yml`：
   - 先在文件输入框输入 `.github/workflows/`
   - 然后点击右侧的 `Create new file` 创建文件夹
   - 再上传 `build.yml`

**方式 B：使用 Git 命令**
```bash
# 在本地 PSNRtool 文件夹中执行
cd /home/just/Desktop/aihdr_evaluation_system/Tools/PSNRtool

# 初始化 Git 仓库
git init

# 添加所有文件
git add .

# 提交
git commit -m "Initial commit"

# 添加远程仓库（替换为你的仓库地址）
git remote add origin https://github.com/你的用户名/PSNR-Tools.git

# 推送到 GitHub
git push -u origin master
```

#### 3. 触发自动构建

上传文件后，GitHub Actions 会自动触发构建流程：

1. 访问你的 GitHub 仓库
2. 点击顶部的 "Actions" 标签
3. 查看构建状态
4. 等待构建完成（通常 2-5 分钟）

#### 4. 下载 exe 文件

**方法 A：从 Actions Artifacts 下载**
1. 在 "Actions" 页面，点击完成的构建任务
2. 滚动到底部的 "Artifacts" 部分
3. 下载 `PSNR_Evaluator_Windows.zip`
4. 解压得到 `PSNR_Evaluator_Windows.exe`

**方法 B：创建 Release 下载**
1. 在 GitHub 仓库页面，点击 "Releases"
2. 点击 "Create a new release"
3. 填写标签版本号（如 `v1.0.0`）和标题
4. 点击 "Publish release"
5. 发布后，Actions 会自动创建 Release 并上传 exe
6. 在 Release 页面下载 `PSNR_Evaluator_Windows.exe`

---

## 方式二：本地手动编译

### 前提条件
- Windows 操作系统
- Python 3.10 或更高版本

### 步骤

#### 1. 安装依赖

```bash
cd /path/to/PSNRtool
pip install -r requirements.txt
pip install pyinstaller
```

#### 2. 编译 exe

```bash
pyinstaller --onefile --windowed --name=PSNR_Evaluator psnr_gui.py
```

**参数说明：**
- `--onefile`: 打包成单个 exe 文件
- `--windowed`: 不显示控制台窗口
- `--name`: 指定输出文件名

#### 3. 找到编译好的文件

编译完成后，exe 文件位于：
```
dist/PSNR_Evaluator.exe
```

---

## 方式三：使用 Docker 编译（跨平台）

### 前提条件
- 已安装 Docker

### 步骤

#### 1. 创建 Dockerfile

在 PSNRtool 文件夹创建 `Dockerfile`：

```dockerfile
FROM python:3.10-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN pip install pyinstaller

COPY . .

RUN pyinstaller --onefile --windowed --name=PSNR_Evaluator psnr_gui.py

CMD ["bash"]
```

#### 2. 构建镜像

```bash
docker build -t psnr-builder .
```

#### 3. 运行容器并提取文件

```bash
# 创建容器
docker run --name psnr-build psnr-builder

# 从容器复制 exe 文件
docker cp psnr-build:/app/dist/PSNR_Evaluator.exe ./PSNR_Evaluator.exe

# 删除容器
docker rm psnr-build
```

---

## 常见问题

### 1. GitHub Actions 构建失败

**问题：** "Script file 'psnr_gui.py' does not exist"

**解决：** 检查文件是否已正确上传到 GitHub 仓库根目录

### 2. 下载的 exe 无法运行

**问题：** Windows 报毒或无法启动

**解决：**
- 在 Windows 安全设置中添加信任
- 或使用本地手动编译方式

### 3. 编译后文件过大

**问题：** exe 文件超过 100MB

**解决：** 这是正常的，PyInstaller 会打包所有依赖库。如需减小体积，可以使用 UPX 压缩：

```bash
pip install upx
pyinstaller --onefile --windowed --upx-dir=/path/to/upx psnr_gui.py
```

---

## 推荐方案

**对于大多数用户，推荐使用方式一（GitHub Actions）**，因为：
1. 无需本地 Windows 环境
2. 构建过程自动化
3. 可以在任何设备（Ubuntu）上触发构建
4. 方便版本管理和发布

如果你需要在本地反复测试修改，推荐使用方式二（本地手动编译）。
