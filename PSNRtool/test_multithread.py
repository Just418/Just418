#!/usr/bin/env python3
"""
PSNR 多线程性能测试脚本
"""

import time
import os
from psnr_evaluator import VideoEvaluator
import argparse

def test_multithread_performance(test_video, reference_video, thread_counts=[1, 2, 4, 8]):
    """
    测试不同线程数的性能

    参数:
        test_video: 待评测视频
        reference_video: 参考视频
        thread_counts: 要测试的线程数列表
    """
    print("=" * 60)
    print("PSNR 多线程性能测试")
    print("=" * 60)
    print(f"待评测视频: {test_video}")
    print(f"参考视频: {reference_video}")
    print(f"测试线程数: {thread_counts}")
    print("=" * 60)

    results = []

    for threads in thread_counts:
        print(f"\n测试线程数: {threads}")
        print("-" * 60)

        start_time = time.time()

        evaluator = VideoEvaluator(
            output_dir="./test_results",
            frame_interval=1,
            scale_factor=1.0,
            num_threads=threads,
            output_threshold=0.0,
            include_frames=False,  # 关闭缩略图以更准确地测试计算性能
            thumbnail_size=120
        )

        result = evaluator.evaluate_videos(test_video, reference_video)

        elapsed_time = time.time() - start_time

        print(f"完成! 耗时: {elapsed_time:.2f} 秒")
        print(f"结果文件: {result}")

        results.append({
            'threads': threads,
            'time': elapsed_time,
            'speedup': 1.0 if threads == 1 else results[0]['time'] / elapsed_time
        })

    # 打印性能总结
    print("\n" + "=" * 60)
    print("性能测试总结")
    print("=" * 60)
    print(f"{'线程数':<10} {'耗时(秒)':<15} {'加速比':<15}")
    print("-" * 60)
    for result in results:
        print(f"{result['threads']:<10} {result['time']:<15.2f} {result['speedup']:<15.2f}x")

    # 理论加速比
    print("\n理论加速比对比:")
    for i, result in enumerate(results):
        threads = result['threads']
        theoretical_speedup = threads if threads > 1 else 1.0
        efficiency = (result['speedup'] / theoretical_speedup) * 100
        print(f"  {threads} 线程: 理论加速比 = {theoretical_speedup:.1f}x, "
              f"实际加速比 = {result['speedup']:.2f}x, "
              f"效率 = {efficiency:.1f}%")

def main():
    parser = argparse.ArgumentParser(description='PSNR 多线程性能测试')
    parser.add_argument('--test', type=str, required=True, help='待评测视频文件路径')
    parser.add_argument('--reference', type=str, required=True, help='参考视频文件路径')
    parser.add_argument('--threads', type=str, default='1,2,4,8',
                       help='要测试的线程数列表，逗号分隔 (默认: 1,2,4,8)')

    args = parser.parse_args()

    if not os.path.exists(args.test):
        print(f"错误: 待评测视频不存在: {args.test}")
        return

    if not os.path.exists(args.reference):
        print(f"错误: 参考视频不存在: {args.reference}")
        return

    # 解析线程数列表
    thread_counts = [int(t.strip()) for t in args.threads.split(',')]

    # 创建测试结果目录
    os.makedirs("./test_results", exist_ok=True)

    # 运行性能测试
    test_multithread_performance(args.test, args.reference, thread_counts)

if __name__ == "__main__":
    main()
