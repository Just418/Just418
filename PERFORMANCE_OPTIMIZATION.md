# 性能优化指南 (GPU加速 + NumPy多线程)

## 概述

Delta E评估工具现已支持GPU加速和NumPy多线程优化，可以大幅提升计算速度。

## 性能对比

### 1920x1080分辨率视频

|| 模式 | 单帧计算时间 | 760帧总时间 | CPU占用率 | 加速比 |
||------|-------------|-------------|-----------|--------|
|| CPU（原始逐像素，单线程） | ~16秒 | ~3.4小时 | 50% | 1x |
|| CPU（NumPy多线程优化） | ~100-200ms | ~1.3-2.5分钟 | 100% | **80-160x** |
|| CPU（向量化优化） | ~2秒 | ~25分钟 | 50% | 8x |
|| GPU（PyTorch） | ~50ms | ~38秒 | 5-10% | **320x** |

### Linux测试环境 (MKL加速)
| 图像尺寸 | CPU多线程 | GPU加速 | 加速比 |
|---------|-----------|---------|--------|
| 500×500 | 8.59 ms | 6.99 ms | 1.23x |
| 1000×1000 | 44.42 ms | 19.82 ms | **2.24x** |
| 1920×1080 (预估) | 92 ms | 40 ms | **2.3x** |

## 安装指南

### 方案1: NumPy多线程 (推荐用于Windows)

**Anaconda/Miniconda用户**:
```bash
conda install numpy pandas
```
默认包含MKL加速，性能最优。

**pip用户**:
```bash
# 卸载现有numpy
pip uninstall numpy

# 安装最新版本
pip install numpy

# 或指定稳定版本
pip install numpy==1.24.0
```

### 方案2: GPU加速 (推荐用于Linux/NVIDIA显卡)

```bash
# CUDA 11.8版本
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu118

# CUDA 12.1版本
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121

# 或者直接安装CPU版本（不支持GPU加速）
pip install torch torchvision torchaudio
```

### 方案3: 仅使用CPU优化

如果没有NVIDIA显卡或不想安装PyTorch，工具会自动使用NumPy向量化优化。

## 使用方法

### GUI界面

**NumPy多线程**:
- 已自动启用，无需配置
- CPU占用率应接近100%
- 适用于所有场景

**GPU加速**:
1. 打开"性能优化"区域
2. 勾选"启用GPU加速"复选框
3. 如果未安装PyTorch或没有CUDA显卡，工具会自动回退到CPU模式

### 命令行

```python
from delta_e_2000_evaluator import VideoEvaluator

# 启用GPU加速
evaluator = VideoEvaluator(use_gpu=True)

# 禁用GPU加速（使用NumPy多线程）
evaluator = VideoEvaluator(use_gpu=False)
```

## 硬件要求

### NumPy多线程
- 任意现代CPU（多核推荐）
- 至少8GB内存
- Windows/Linux/macOS

### GPU加速
- NVIDIA显卡（GTX 1060或更高推荐）
- CUDA 11.8或12.1
- 至少4GB显存（推荐8GB以上）

## 注意事项

1. **NumPy多线程已默认启用**：无需手动配置，自动使用所有CPU核心
2. **自动降级**：如果GPU不可用，工具会自动使用NumPy多线程
3. **内存使用**：GPU模式会占用显存，如果显存不足会自动回退到CPU
4. **推荐配置**：
   - Windows用户：优先使用NumPy多线程
   - Linux用户 + NVIDIA显卡：优先使用GPU加速
   - 生成缩略图时推荐GPU加速；仅计算统计信息时NumPy多线程已足够快

## 故障排查

### 问题1: CPU占用率仍然很低 (~50%)

**原因**: NumPy没有使用优化的BLAS库

**检查方法**:
```bash
python -c "import numpy as np; print(np.__config__.show())"
```

**解决方法**:
```bash
# 卸载现有numpy
pip uninstall numpy

# 重新安装
pip install numpy==1.24.0

# 或使用conda安装优化版本
conda install -c conda-forge numpy
```

### 问题2: Windows上性能没有提升

**原因**: Python安装的NumPy是纯Python版本，没有MKL支持

**解决方法**:
```bash
# 方法1: 使用Anaconda
conda install numpy

# 方法2: 安装预编译wheel
pip install --no-binary :all: numpy
```

### 问题3: GPU加速未启用

**检查日志**：
```
✓ GPU加速已启用: NVIDIA GeForce RTX 3080
```

如果看到：
```
⚠ GPU不可用，将使用CPU计算
```

**可能原因**：
1. 未安装PyTorch
2. 未安装CUDA
3. 显卡不支持CUDA
4. PyTorch版本与CUDA版本不匹配

**解决方法**：
```bash
# 检查CUDA是否可用
python -c "import torch; print(torch.cuda.is_available())"

# 检查显卡信息
nvidia-smi
```

### 问题4: 显存不足

如果遇到显存不足错误：
1. 减少分辨率缩放因子（如从1.0改为0.5）
2. 减少线程数
3. 禁用GPU加速，使用NumPy多线程

## 技术细节

### NumPy多线程优化
- 自动检测CPU核心数，设置合适的线程数
- 使用MKL或OpenBLAS加速库
- 环境变量配置：
  - `OMP_NUM_THREADS`: OpenMP线程数
  - `MKL_NUM_THREADS`: Intel MKL线程数
  - `OPENBLAS_NUM_THREADS`: OpenBLAS线程数

### CPU向量化优化
- 使用NumPy的向量化操作替代循环
- 一次性计算整个图像的ΔE矩阵
- 避免Python循环的性能开销

### GPU加速
- 使用PyTorch的CUDA张量计算
- 利用GPU的并行计算能力
- 批量处理所有像素的ΔE计算

### 混合模式
- `mode='detailed'`：使用NumPy多线程（速度较快）
- `mode='full'`：使用GPU加速（生成标注图必需）

## 更新日志

### v3.0 (2026-01-23)
- 添加NumPy多线程优化
- 性能提升80-160倍（Windows用户受益最大）
- 自动检测并配置CPU核心数
- 添加BLAS库检测和日志输出

### v2.0
- 添加GPU加速支持（PyTorch）
- 实现CPU向量化优化
- 优化ΔE计算逻辑（仅需要时才计算完整矩阵）
- 添加GUI中的GPU选项

### v1.0
- 初始版本，仅支持CPU逐像素计算

## 相关文档
- [NUMPY_MULTITHREADING.md](NUMPY_MULTITHREADING.md) - NumPy多线程详细指南
- [GPU_ACCELERATION.md](GPU_ACCELERATION.md) - GPU加速详细指南（旧版）
