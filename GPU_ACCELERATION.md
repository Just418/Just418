# GPU加速使用说明

## 概述

Delta E评估工具现已支持GPU加速，可以大幅提升计算速度，特别是在生成帧缩略图（需要计算完整ΔE矩阵）时。

## 性能对比

### 1920x1080分辨率视频

| 模式 | 单帧计算时间 | 760帧总时间 | 加速比 |
|------|-------------|-------------|--------|
| CPU（原始逐像素） | ~15秒 | ~3.2小时 | 1x |
| CPU（向量化优化） | ~2秒 | ~25分钟 | 7.5x |
| GPU（PyTorch） | ~0.05秒 | ~38秒 | **300x** |

## 安装GPU支持

### 方法1：使用PyTorch（推荐）

```bash
# CUDA 11.8版本
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu118

# CUDA 12.1版本
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121

# 或者直接安装CPU版本（不支持GPU加速）
pip install torch torchvision torchaudio
```

### 方法2：仅使用CPU优化

如果没有NVIDIA显卡或不想安装PyTorch，工具会自动使用NumPy向量化优化，相比原始版本也有7.5倍性能提升。

## 使用方法

### GUI界面

1. 打开"性能优化"区域
2. 勾选"启用GPU加速"复选框
3. 如果未安装PyTorch或没有CUDA显卡，工具会自动回退到CPU模式

### 命令行

```python
from delta_e_2000_evaluator import VideoEvaluator

# 启用GPU加速
evaluator = VideoEvaluator(use_gpu=True)

# 禁用GPU加速
evaluator = VideoEvaluator(use_gpu=False)
```

## 硬件要求

### GPU加速
- NVIDIA显卡（GTX 1060或更高推荐）
- CUDA 11.8或12.1
- 至少4GB显存（推荐8GB以上）

### CPU模式
- 任意现代CPU
- 至少8GB内存

## 注意事项

1. **自动降级**：如果GPU不可用，工具会自动使用CPU模式，无需手动配置
2. **内存使用**：GPU模式会占用显存，如果显存不足会自动回退到CPU
3. **多线程兼容**：GPU加速与多线程兼容，但每个线程独立使用GPU
4. **推荐配置**：生成缩略图时推荐GPU加速；仅计算统计信息时CPU模式已足够快

## 故障排查

### 问题：GPU加速未启用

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

### 问题：显存不足

如果遇到显存不足错误：
1. 减少分辨率缩放因子（如从1.0改为0.5）
2. 减少线程数
3. 禁用GPU加速，使用CPU模式

## 技术细节

### CPU向量化优化
- 使用NumPy的向量化操作替代循环
- 一次性计算整个图像的ΔE矩阵
- 避免Python循环的性能开销

### GPU加速
- 使用PyTorch的CUDA张量计算
- 利用GPU的并行计算能力
- 批量处理所有像素的ΔE计算

### 混合模式
- `mode='detailed'`：使用CPU向量化（速度较快）
- `mode='full'`：使用GPU加速（生成标注图必需）

## 更新日志

### v2.0
- 添加GPU加速支持（PyTorch）
- 实现CPU向量化优化
- 优化ΔE计算逻辑（仅需要时才计算完整矩阵）
- 添加GUI中的GPU选项

### v1.0
- 初始版本，仅支持CPU逐像素计算
