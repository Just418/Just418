#!/usr/bin/env python3
"""
多线程性能测试 - 模拟版本（不需要实际视频）
"""

import time
import numpy as np
import os
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading

def simulate_frame_processing(frame_idx, size=(1920, 1080, 3), include_thumbnail=False):
    """
    模拟单帧的PSNR计算

    参数:
        frame_idx: 帧索引
        size: 图像尺寸
        include_thumbnail: 是否生成缩略图
    """
    # 模拟图像数据
    img1 = np.random.randint(0, 255, size, dtype=np.uint8)
    img2 = np.random.randint(0, 255, size, dtype=np.uint8)

    # 模拟PSNR计算（CPU密集型操作）
    img1_float = img1.astype(np.float64)
    img2_float = img2.astype(np.float64)
    mse = np.mean((img1_float - img2_float) ** 2)

    if mse > 0:
        psnr = 20 * np.log10(255.0 / np.sqrt(mse))
    else:
        psnr = float('inf')

    # 模拟缩略图生成（如果需要）
    if include_thumbnail:
        thumbnail = np.random.randint(0, 255, (120, 120, 3), dtype=np.uint8)

    return {
        'frame_idx': frame_idx,
        'psnr': psnr
    }

def test_multithread_performance(num_frames=100, thread_counts=[1, 2, 4, 8, 12], include_thumbnail=False):
    """
    测试不同线程数的性能

    参数:
        num_frames: 总帧数
        thread_counts: 要测试的线程数列表
        include_thumbnail: 是否包含缩略图生成
    """
    print("=" * 80)
    print("PSNR 多线程性能测试（模拟版本）")
    print("=" * 80)
    print(f"总帧数: {num_frames}")
    print(f"测试线程数: {thread_counts}")
    print(f"包含缩略图: {include_thumbnail}")
    print(f"图像分辨率: 1920x1080")
    print("=" * 80)

    results = []

    for threads in thread_counts:
        print(f"\n测试线程数: {threads}")
        print("-" * 80)

        start_time = time.time()

        # 重置进度计数器
        processed_count = 0
        progress_lock = threading.Lock()

        if threads == 1:
            # 单线程模式
            frame_indices = list(range(num_frames))
            for frame_idx in frame_indices:
                result = simulate_frame_processing(frame_idx, include_thumbnail=include_thumbnail)
                processed_count += 1

                if processed_count % 20 == 0:
                    print(f"  已处理 {processed_count}/{num_frames} 帧")
        else:
            # 多线程模式
            frame_indices = list(range(num_frames))
            with ThreadPoolExecutor(max_workers=threads) as executor:
                # 提交所有任务
                futures = {
                    executor.submit(
                        simulate_frame_processing,
                        frame_idx,
                        include_thumbnail=include_thumbnail
                    ): frame_idx
                    for frame_idx in frame_indices
                }

                # 收集结果
                for future in as_completed(futures):
                    result = future.result()

                    # 更新进度
                    with progress_lock:
                        processed_count += 1
                        if processed_count % 20 == 0:
                            print(f"  已处理 {processed_count}/{num_frames} 帧")

        elapsed_time = time.time() - start_time

        print(f"\n✓ 完成! 耗时: {elapsed_time:.2f} 秒")
        print(f"  每帧平均时间: {elapsed_time / num_frames * 1000:.2f} 毫秒")
        print(f"  每秒处理帧数: {num_frames / elapsed_time:.2f} FPS")

        speedup = 1.0 if threads == 1 else results[0]['time'] / elapsed_time
        results.append({
            'threads': threads,
            'time': elapsed_time,
            'fps': num_frames / elapsed_time,
            'speedup': speedup
        })

    # 打印性能总结
    print("\n" + "=" * 80)
    print("性能测试总结")
    print("=" * 80)
    print(f"{'线程数':<10} {'耗时(秒)':<15} {'每帧耗时(ms)':<15} {'FPS':<15} {'加速比':<15}")
    print("-" * 80)
    for result in results:
        print(f"{result['threads']:<10} {result['time']:<15.2f} "
              f"{result['time']/num_frames*1000:<15.2f} "
              f"{result['fps']:<15.2f} {result['speedup']:<15.2f}x")

    # 理论加速比对比
    print("\n" + "=" * 80)
    print("加速比分析")
    print("=" * 80)
    for i, result in enumerate(results):
        threads = result['threads']
        if threads > 1:
            theoretical_speedup = threads
            efficiency = (result['speedup'] / theoretical_speedup) * 100
            print(f"  {threads} 线程:")
            print(f"    理论加速比 = {theoretical_speedup:.1f}x")
            print(f"    实际加速比 = {result['speedup']:.2f}x")
            print(f"    效率 = {efficiency:.1f}%")

    # 最优线程数推荐
    best_result = max(results[1:], key=lambda x: x['speedup'])  # 跳过单线程
    print("\n" + "=" * 80)
    print("推荐配置")
    print("=" * 80)
    print(f"  最优线程数: {best_result['threads']}")
    print(f"  加速比: {best_result['speedup']:.2f}x")
    print(f"  每秒处理帧数: {best_result['fps']:.2f} FPS")

    # CPU 信息
    cpu_count = os.cpu_count()
    print(f"\n系统信息:")
    print(f"  CPU 核心数: {cpu_count}")
    print(f"  推荐线程数: {min(cpu_count, 12)}")

def main():
    import argparse

    parser = argparse.ArgumentParser(description='PSNR 多线程性能测试（模拟版本）')
    parser.add_argument('--frames', type=int, default=100,
                       help='总帧数 (默认: 100)')
    parser.add_argument('--threads', type=str, default='1,2,4,8,12',
                       help='要测试的线程数列表，逗号分隔 (默认: 1,2,4,8,12)')
    parser.add_argument('--with-thumbnails', action='store_true',
                       help='包含缩略图生成（模拟）')

    args = parser.parse_args()

    # 解析线程数列表
    thread_counts = [int(t.strip()) for t in args.threads.split(',')]

    # 运行性能测试
    test_multithread_performance(
        num_frames=args.frames,
        thread_counts=thread_counts,
        include_thumbnail=args.with_thumbnails
    )

if __name__ == "__main__":
    main()
