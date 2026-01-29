# PSNR 多线程快速参考

## 一键使用

### 最快速度
```bash
python psnr_evaluator.py --test video.mp4 --reference ref.mp4 --threads 0 --interval 5 --scale 0.5
```

### 平衡模式
```bash
python psnr_evaluator.py --test video.mp4 --reference ref.mp4 --threads 0
```

### 最高精度
```bash
python psnr_evaluator.py --test video.mp4 --reference ref.mp4 --threads 1 --no-frames
```

## 线程数选择

| CPU 核心数 | 推荐线程数 |
|-----------|-----------|
| 2 核 | 1-2 |
| 4 核 | 4 |
| 8 核 | 8 |
| 12 核 | 12 |
| 16+ 核 | 12-16 |

## 性能对比

| 模式 | 相对速度 | 适用场景 |
|------|---------|---------|
| 单线程 | 1x | 低内存、低CPU |
| 4 线程 | 3x | 4核CPU |
| 8 线程 | 5x | 8核CPU |
| 12 线程 | 6-7x | 12核CPU |

## 参数说明

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `--threads` | 0 | 0=自动，1=单线程，>1=多线程 |
| `--interval` | 1 | 帧采样间隔（越大越快） |
| `--scale` | 1.0 | 分辨率缩放（越小越快） |
| `--no-frames` | False | 不生成缩略图（更快） |

## 常见问题

**Q: 多线程反而更慢？**
A: 使用 `--no-frames` 或增加 `--interval`

**Q: 内存不足？**
A: 减少 `--threads` 或减小 `--scale`

**Q: CPU 占用率低？**
A: 增加 `--threads` 或减小 `--scale`

## 性能测试

```bash
python test_multithread.py --test test.mp4 --reference ref.mp4 --threads 1,2,4,8
```

## 更多信息

- 详细指南：`MULTITHREADING_GUIDE.md`
- 更新说明：`MULTITHREADING_UPDATE.md`
- 主文档：`README.md`
