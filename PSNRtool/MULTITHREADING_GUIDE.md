# PSNR 工具多线程使用指南

## 概述

PSNR 工具现已支持多线程并行处理，可以同时处理多个帧，显著提升评估速度。

## 核心特性

### 1. 自动线程数检测
- 默认情况下，工具会自动检测系统的 CPU 核心数
- 使用所有可用的 CPU 核心来最大化性能
- 对于大多数场景，自动检测是最优选择

### 2. 线程数自定义
- 可以手动指定使用的线程数
- 支持从单线程到多线程的灵活配置
- 适合在不同硬件环境下进行性能调优

### 3. 线程安全
- 使用线程锁保护共享资源
- 确保结果收集的正确性
- 支持实时进度更新

## 使用方法

### 命令行使用

#### 自动检测线程数（推荐）
```bash
python psnr_evaluator.py --test video1.mp4 --reference video2.mp4 --threads 0
```
`--threads 0` 表示自动检测 CPU 核心数并使用所有核心。

#### 指定线程数
```bash
# 使用 4 个线程
python psnr_evaluator.py --test video1.mp4 --reference video2.mp4 --threads 4

# 使用 8 个线程
python psnr_evaluator.py --test video1.mp4 --reference video2.mp4 --threads 8

# 强制单线程（禁用多线程）
python psnr_evaluator.py --test video1.mp4 --reference video2.mp4 --threads 1
```

#### 性能优化组合
```bash
# 多线程 + 帧采样 + 分辨率缩放
python psnr_evaluator.py --test video1.mp4 --reference video2.mp4 \
    --threads 8 \
    --interval 5 \
    --scale 0.5
```

### Python 代码中使用

```python
from psnr_evaluator import VideoEvaluator

# 自动线程数
evaluator = VideoEvaluator(
    num_threads=0,  # 自动检测CPU核心数
    frame_interval=1,
    scale_factor=1.0
)

# 指定线程数
evaluator = VideoEvaluator(
    num_threads=8,  # 使用8个线程
    frame_interval=1,
    scale_factor=1.0
)

# 执行评估
result = evaluator.evaluate_videos("test.mp4", "reference.mp4")
```

### 性能测试

使用提供的性能测试脚本来评估不同线程数的性能：

```bash
# 测试不同线程数的性能
python test_multithread.py --test video1.mp4 --reference video2.mp4 --threads 1,2,4,8

# 测试更多线程数
python test_multithread.py --test video1.mp4 --reference video2.mp4 --threads 1,4,8,12,16
```

测试输出示例：
```
============================================================
性能测试总结
============================================================
线程数      耗时(秒)        加速比
------------------------------------------------------------
1           120.50          1.00x
2           65.30           1.85x
4           35.20           3.42x
8           20.10           6.00x
12          18.50           6.51x
```

## 性能提升

### 预期加速比

| CPU 核心数 | 理论加速比 | 实际加速比 | 效率 |
|-----------|-----------|-----------|------|
| 2 核 | 2.0x | 1.6-1.8x | 80-90% |
| 4 核 | 4.0x | 3.0-3.5x | 75-88% |
| 8 核 | 8.0x | 5.0-6.0x | 63-75% |
| 12 核 | 12.0x | 6.0-7.0x | 50-58% |

**注意：** 实际加速比受以下因素影响：
- 视频 I/O 速度（磁盘读取速度）
- 视频分辨率（高分辨率视频计算时间更长，加速比更高）
- 缩略图生成（如果启用，会降低加速比）
- 系统负载（其他程序占用 CPU 资源）

### 最佳实践

#### 场景 1：快速预览
```bash
# 低分辨率 + 多线程 + 帧采样
python psnr_evaluator.py --test video.mp4 --reference ref.mp4 \
    --threads 8 \
    --interval 10 \
    --scale 0.25
```
适用于：快速了解视频质量，不需要精确结果。

#### 场景 2：标准评估
```bash
# 原始分辨率 + 多线程
python psnr_evaluator.py --test video.mp4 --reference ref.mp4 \
    --threads 8 \
    --interval 1 \
    --scale 1.0
```
适用于：常规评估，平衡速度和精度。

#### 场景 3：高精度评估
```bash
# 原始分辨率 + 单线程 + 不生成缩略图
python psnr_evaluator.py --test video.mp4 --reference ref.mp4 \
    --threads 1 \
    --interval 1 \
    --scale 1.0 \
    --no-frames
```
适用于：需要最高精度的评估场景。

#### 场景 4：批量处理
```bash
# 使用所有CPU核心 + 帧采样
for file in test_*.mp4; do
    python psnr_evaluator.py --test "$file" --reference reference.mp4 \
        --threads 0 \
        --interval 5 \
        --scale 0.5
done
```
适用于：批量处理多个视频文件。

## 技术细节

### 多线程实现

使用 `concurrent.futures.ThreadPoolExecutor` 实现线程池：

1. **预读取帧**：在多线程处理前，预先读取所有需要处理的帧
2. **并行计算**：每个线程独立处理一帧的 PSNR 计算
3. **结果收集**：使用线程安全的字典存储结果
4. **进度跟踪**：使用线程锁保护进度计数器

### 线程数选择建议

- **少于 4 核 CPU**：使用单线程或 2 线程
- **4-8 核 CPU**：使用 4-8 线程
- **8-12 核 CPU**：使用 8-12 线程
- **12+ 核 CPU**：使用 12-16 线程（超过 16 线程收益递减）

### 内存使用

多线程会增加内存使用量：
- 单线程：约 2-3 GB
- 4 线程：约 4-6 GB
- 8 线程：约 8-12 GB

如果内存不足，可以：
1. 减少线程数
2. 减小 `scale_factor`
3. 增加 `frame_interval`

## 故障排查

### 问题 1：多线程反而更慢

**可能原因：**
- 视频文件 I/O 成为瓶颈（磁盘速度慢）
- 缩略图生成占用大量时间
- 视频帧数太少（多线程开销大于收益）

**解决方案：**
```bash
# 禁用缩略图
python psnr_evaluator.py --test video.mp4 --reference ref.mp4 \
    --threads 8 --no-frames

# 增加帧采样
python psnr_evaluator.py --test video.mp4 --reference ref.mp4 \
    --threads 8 --interval 10
```

### 问题 2：CPU 占用率不到 100%

**可能原因：**
- 线程数设置过少
- I/O 等待时间过长
- Python GIL（全局解释器锁）限制

**解决方案：**
```bash
# 增加线程数
python psnr_evaluator.py --test video.mp4 --reference ref.mp4 \
    --threads 16

# 减小分辨率（减少 I/O 时间）
python psnr_evaluator.py --test video.mp4 --reference ref.mp4 \
    --threads 8 --scale 0.5
```

### 问题 3：内存不足

**可能原因：**
- 线程数过多
- 视频分辨率过高
- 同时处理过多帧

**解决方案：**
```bash
# 减少线程数
python psnr_evaluator.py --test video.mp4 --reference ref.mp4 \
    --threads 4

# 降低分辨率
python psnr_evaluator.py --test video.mp4 --reference ref.mp4 \
    --threads 8 --scale 0.25
```

## 更新日志

### v2.0 (2026-01-25)
- ✅ 添加多线程并行处理支持
- ✅ 自动检测 CPU 核心数
- ✅ 添加线程安全的结果收集机制
- ✅ 添加多线程性能测试脚本
- ✅ 更新文档和使用指南
- ✅ 性能提升 5-7 倍（12 核 CPU）

### v1.0
- 初始版本，单线程处理
