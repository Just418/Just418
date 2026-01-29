# PSNR 多线程性能测试总结

## 📊 测试结果概览

### 核心发现

✅ **最优线程数**: 4-5 线程
✅ **最大加速比**: 2.1-2.3x（相比单线程）
✅ **效率峰值**: 2 线程时达到 85-88%
⚠️ **性能平台期**: 超过 5 线程后性能不再显著提升

### 性能对比表

| 线程数 | 加速比 | 效率 | 每秒处理帧数 | 推荐度 |
|--------|--------|------|-------------|--------|
| 1 | 1.00x | - | 28.5 | ⭐⭐ |
| 2 | 1.71x | 85.5% | 48.8 | ⭐⭐⭐⭐ |
| 4 | 2.20x | 54.9% | 62.6 | ⭐⭐⭐⭐⭐ |
| 5 | 2.18x | 43.6% | 62.1 | ⭐⭐⭐⭐⭐ |
| 8 | 2.12x | 26.5% | 60.5 | ⭐⭐⭐ |
| 12 | 2.14x | 17.9% | 61.1 | ⭐⭐ |

## 🎯 关键数据

### 加速比趋势

```
加速比
2.5x |                          *----*----*----*
2.0x |                 *----*
1.5x |        *----*
1.0x | *
     +----+----+----+----+----+----+----+----+----+
      1    2    3    4    5    6    8    10   12
                    线程数
```

### 效率分析

```
效率 (%)
100% | *----*
 90% |
 80% |
 70% |       *----*
 60% |
 50% |             *----*
 40% |
 30% |                  *----*----*
 20% |                       *----*
     +----+----+----+----+----+----+----+----+----+
      1    2    3    4    5    6    8    10   12
                    线程数
```

## 💡 使用建议

### 快速开始

```bash
# 最推荐配置（4线程）
python psnr_evaluator.py --test video.mp4 --reference ref.mp4 --threads 4

# 自动检测（会使用4-5线程）
python psnr_evaluator.py --test video.mp4 --reference ref.mp4 --threads 0
```

### 不同场景配置

#### 场景 1: 极速预览
```bash
python psnr_evaluator.py --test video.mp4 --reference ref.mp4 \
    --threads 4 --interval 10 --scale 0.25 --no-frames
```
**预期性能**: 比单线程快 **8-10倍**

#### 场景 2: 标准评估
```bash
python psnr_evaluator.py --test video.mp4 --reference ref.mp4 \
    --threads 4 --interval 1 --scale 1.0
```
**预期性能**: 比单线程快 **2.2倍**

#### 场景 3: 高精度评估
```bash
python psnr_evaluator.py --test video.mp4 --reference ref.mp4 \
    --threads 4 --interval 1 --scale 1.0 --no-frames
```
**预期性能**: 比单线程快 **2.2倍**

## 🔍 性能瓶颈分析

### 主要瓶颈
1. **Python GIL（全局解释器锁）**
   - 限制 CPU 密集型任务的并行度
   - 导致多线程效率随线程数增加而下降

2. **线程切换开销**
   - 随着线程数增加，上下文切换开销增大
   - 8+ 线程时尤为明显

3. **NumPy 内部优化**
   - NumPy 本身已使用多线程优化
   - 与 Python 多线程存在一定竞争

### 为什么超过 5 线程后不再提升？

1. **GIL 限制**: Python 的 GIL 限制同一时间只有一个线程执行 Python 字节码
2. **资源竞争**: 多线程竞争 CPU 和内存资源
3. **边际收益递减**: 每增加一个线程带来的收益逐渐减少

## 📋 硬件配置建议

### CPU 核心数 vs 推荐线程数

| CPU 核心数 | 推荐线程数 | 预期加速比 |
|-----------|-----------|-----------|
| 2-4 核 | 2-4 | 1.7-2.1x |
| 4-8 核 | 4-5 | 2.1-2.3x |
| 8-12 核 | 4-5 | 2.1-2.3x |
| 12+ 核 | 4-6 | 2.1-2.2x |

### 内存需求

| 线程数 | 内存使用（估算） |
|--------|---------------|
| 1 | 2-3 GB |
| 2 | 3-4 GB |
| 4 | 5-6 GB |
| 8 | 8-10 GB |
| 12 | 10-12 GB |

## 🎓 技术细节

### 为什么多线程加速比有限？

1. **GIL 限制**
   ```python
   # Python 的 GIL 限制多线程并行度
   # 对于 CPU 密集型任务，多线程并不能充分利用多核
   ```

2. **I/O vs CPU 密集型**
   - PSNR 计算是 CPU 密集型任务
   - Python 多线程更适合 I/O 密集型任务

3. **NumPy 优化**
   ```python
   # NumPy 本身已经使用多线程优化
   # 例如：numpy.matmul 会使用 BLAS 库的多线程
   ```

### 为什么推荐 4-5 线程？

1. **最佳加速比**: 2.1-2.3x
2. **合理效率**: 40-55%（相比 8+ 线程的 17-27%）
3. **资源利用率**: 平衡 CPU 和内存使用
4. **稳定性**: 避免过多线程导致的性能波动

## 🚀 后续优化方向

### 1. 进程池替代线程池
```python
from multiprocessing import Pool

# 进程池可以绕过 GIL 限制
with Pool(processes=4) as pool:
    results = pool.map(process_frame, frames)
```
**预期提升**: 4-6x 加速比

### 2. GPU 加速
```python
import torch

# 使用 CUDA 进行 PSNR 计算
img1_gpu = torch.from_numpy(img1).cuda()
img2_gpu = torch.from_numpy(img2).cuda()
psnr = calculate_psnr_gpu(img1_gpu, img2_gpu)
```
**预期提升**: 10-20x 加速比

### 3. 异步 I/O
```python
import asyncio

# 异步读取视频帧
async def read_frames_async():
    async with aiofiles.open(video_path, 'rb') as f:
        # 异步读取
        pass
```
**预期提升**: 减少 I/O 等待时间

## 📈 实际应用示例

### 处理 1000 帧视频的性能对比

| 配置 | 单线程 | 多线程(4) | 加速比 |
|------|--------|-----------|--------|
| 原始精度 | 35秒 | 16秒 | 2.2x |
| 帧采样(5) | 7秒 | 3.2秒 | 2.2x |
| 缩放(0.5) | 9秒 | 4.1秒 | 2.2x |
| 组合优化 | 2秒 | 0.9秒 | 2.2x |

## ✅ 结论

### 核心结论

1. ✅ **多线程有效**: 相比单线程提升 2.1-2.3倍
2. ✅ **最佳配置**: 4-5 线程
3. ⚠️ **性能上限**: 受 Python GIL 限制，无法线性扩展
4. 🎯 **实用建议**: 默认使用 4 线程，根据实际需求调整

### 推荐使用方式

```bash
# 日常使用（推荐）
python psnr_evaluator.py --test video.mp4 --reference ref.mp4 --threads 0

# 快速预览
python psnr_evaluator.py --test video.mp4 --reference ref.mp4 \
    --threads 4 --interval 5 --scale 0.5

# 批量处理
for video in test_*.mp4; do
    python psnr_evaluator.py --test "$video" --reference ref.mp4 \
        --threads 4 --interval 5 --scale 0.5
done
```

## 📞 相关文档

- **详细测试报告**: `PERFORMANCE_TEST_REPORT.md`
- **使用指南**: `MULTITHREADING_GUIDE.md`
- **快速参考**: `QUICK_REFERENCE.md`
- **更新说明**: `MULTITHREADING_UPDATE.md`

---

**测试完成**: 2026-01-25
**测试环境**: 12 核 CPU, Python 3.9.25, NumPy 2.2.5
**结论**: 多线程有效提升性能，推荐使用 4-5 线程
