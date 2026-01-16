# Windows 可执行文件打包指南

## 方法一：在Windows上打包（推荐）

### 1. 安装依赖

```cmd
pip install -r requirements-build.txt
```

### 2. 执行打包脚本

```cmd
python build_windows_exe.py
```

### 3. 获取可执行文件

打包完成后，在 `dist` 目录下找到：
- `DeltaE00_Evaluator.exe` - GUI版本（图形界面）
- `delta_e_2000_evaluator_cli.exe` - 命令行版本

---

## 方法二：在Linux上打包Windows exe（跨平台）

### 安装 PyInstaller

```bash
pip install pyinstaller>=5.0.0
```

### 方式1：使用 wine + PyInstaller（复杂，不推荐）

需要安装 wine 环境，配置较为复杂。

### 方式2：使用 pyinstaller-cross（简单，但功能有限）

```bash
pip install pyinstaller-cross
pyinstaller-cross --onefile --windowed delta_e_2000_gui.py
```

---

## 方法三：使用在线服务（最简单）

### 推荐：PyInstaller Online打包服务

1. 访问在线打包网站：
   - https://www.pyinstaller.org/
   - 或使用 GitHub Actions 自动打包

2. 上传源代码文件：
   - `delta_e_2000_gui.py`
   - `delta_e_2000_evaluator.py`
   - `requirements.txt`

3. 下载生成的 exe 文件

---

## 推荐方案：使用 GitHub Actions 自动构建

在项目中创建 `.github/workflows/build.yml`:

```yaml
name: Build Windows EXE

on:
  push:
    tags:
      - 'v*'
  workflow_dispatch:

jobs:
  build:
    runs-on: windows-latest
    steps:
    - uses: actions/checkout@v3

    - name: Set up Python
      uses: actions/setup-python@v4
      with:
        python-version: '3.9'

    - name: Install dependencies
      run: |
        pip install -r Tools/requirements-build.txt

    - name: Build EXE
      run: |
        cd Tools
        python build_windows_exe.py

    - name: Upload artifact
      uses: actions/upload-artifact@v3
      with:
        name: DeltaE00_Evaluator
        path: Tools/dist/*.exe
```

推送代码后，GitHub会自动构建Windows exe并提供下载。

---

## 手动打包命令

如果不想使用打包脚本，可以手动执行：

```cmd
# GUI版本
pyinstaller --name=DeltaE00_Evaluator --windowed --onefile delta_e_2000_gui.py

# 命令行版本
pyinstaller --name=delta_e_2000_evaluator_cli --console --onefile delta_e_2000_evaluator.py
```

---

## 注意事项

1. **首次运行exe可能较慢** - PyInstaller打包的程序首次启动需要解压文件
2. **杀毒软件可能报毒** - PyInstaller打包的程序常被误报，可以添加白名单
3. **文件大小** - 打包后的exe可能很大（约100-300MB），这是正常的
4. **分发时无需安装Python** - exe是独立的，用户电脑不需要安装Python

---

## 常见问题

### Q: 打包失败怎么办？
A: 确保：
- 安装了所有依赖：`pip install -r requirements-build.txt`
- 使用Python 3.8-3.10版本
- 在Windows环境下打包

### Q: exe太大怎么办？
A: 使用 `--exclude-module` 排除不需要的模块：
```cmd
pyinstaller --exclude-module tkinter --exclude-module matplotlib ...
```

### Q: 用户运行exe缺少dll？
A: 使用 `--collect-all` 或手动将dll放入exe同级目录
