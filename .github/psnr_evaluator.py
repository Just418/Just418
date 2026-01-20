#!/usr/bin/env python3
"""
PSNR (Peak Signal-to-Noise Ratio) 视频质量评估工具
Peak Signal-to-Noise Ratio Video Quality Evaluation Tool

支持Windows和Ubuntu平台，用于评估两个视频之间的质量差异。
PSNR 值越大表示视频质量越好，通常 30dB 以上为优秀。
"""

import sys
import os
import cv2
import numpy as np
import pandas as pd
from pathlib import Path
from typing import Dict, Any
import logging
from datetime import datetime
import argparse

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class PSNRCalculator:
    """PSNR 质量评估计算器"""

    def __init__(self):
        pass

    def calculate_psnr(self, img1: np.ndarray, img2: np.ndarray) -> float:
        """
        计算两个图像之间的 PSNR 值

        参数:
            img1: 第一个图像 (BGR 或 RGB)
            img2: 第二个图像 (BGR 或 RGB)

        返回:
            psnr: PSNR 值 (dB)
        """
        # 确保图像尺寸相同
        if img1.shape != img2.shape:
            img2 = cv2.resize(img2, (img1.shape[1], img1.shape[0]))

        # 确保数据类型一致
        img1 = img1.astype(np.float64)
        img2 = img2.astype(np.float64)

        # 计算均方误差 (MSE)
        mse = np.mean((img1 - img2) ** 2)

        # 如果 MSE 为 0，表示图像完全相同
        if mse == 0:
            return float('inf')

        # 计算 PSNR
        max_pixel = 255.0
        psnr = 20 * np.log10(max_pixel / np.sqrt(mse))

        return psnr


class VideoEvaluator:
    """视频评估器"""

    def __init__(self, output_dir: str = "./evaluation_results",
                 frame_interval: int = 1,
                 scale_factor: float = 1.0,
                 num_threads: int = 1,
                 output_threshold: float = 0.0):
        """
        初始化视频评估器

        参数:
            output_dir: 输出目录
            frame_interval: 帧采样间隔（1=每帧都处理，2=每2帧处理1帧，以此类推）
            scale_factor: 分辨率缩放因子（1.0=原始分辨率，0.5=缩小一半，0.25=缩小到1/4）
            num_threads: 线程数（1=单线程，>1=多线程，暂未实现）
            output_threshold: 输出阈值（平均PSNR值小于此值时才输出文件）
                            PSNR值越大质量越好，建议: 0.0=全部输出, 30.0=输出有问题视频, 25.0=仅输出严重问题
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self.psnr_calculator = PSNRCalculator()
        self.frame_interval = frame_interval
        self.scale_factor = scale_factor
        self.num_threads = num_threads
        self.output_threshold = output_threshold

        logger.info(f"视频评估器初始化完成，输出目录: {self.output_dir}")

    def get_video_info(self, video_path: str) -> Dict[str, Any]:
        """
        获取视频信息

        参数:
            video_path: 视频文件路径

        返回:
            Dict: 视频信息
        """
        cap = cv2.VideoCapture(video_path)

        if not cap.isOpened():
            raise ValueError(f"无法打开视频文件: {video_path}")

        info = {
            'fps': cap.get(cv2.CAP_PROP_FPS),
            'frame_count': int(cap.get(cv2.CAP_PROP_FRAME_COUNT)),
            'width': int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
            'height': int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
            'duration': cap.get(cv2.CAP_PROP_FRAME_COUNT) / cap.get(cv2.CAP_PROP_FPS)
        }

        cap.release()
        return info

    def evaluate_videos(self, test_video_path: str, reference_video_path: str,
                        progress_callback=None) -> str:
        """
        评估两个视频的质量差异

        参数:
            test_video_path: 待评测视频路径
            reference_video_path: 标准参考视频路径
            progress_callback: 进度回调函数，格式为 callback(current, total)

        返回:
            str: 输出Excel文件路径 (如果低于阈值则返回 None)
        """
        logger.info(f"开始评估视频:")
        logger.info(f"  待评测视频: {test_video_path}")
        logger.info(f"  参考视频: {reference_video_path}")
        logger.info(f"  优化设置: 采样间隔={self.frame_interval}, "
                   f"分辨率缩放={self.scale_factor:.2f}, 线程数={self.num_threads}")

        # 获取视频信息
        test_info = self.get_video_info(test_video_path)
        ref_info = self.get_video_info(reference_video_path)

        logger.info(f"待评测视频信息: 帧数={test_info['frame_count']}, "
                   f"FPS={test_info['fps']:.2f}, 时长={test_info['duration']:.2f}s, "
                   f"分辨率={test_info['width']}x{test_info['height']}")
        logger.info(f"参考视频信息: 帧数={ref_info['frame_count']}, "
                   f"FPS={ref_info['fps']:.2f}, 时长={ref_info['duration']:.2f}s, "
                   f"分辨率={ref_info['width']}x{ref_info['height']}")

        # 确定最小帧数
        min_frame_count = min(test_info['frame_count'], ref_info['frame_count'])

        # 计算实际需要处理的帧数（考虑采样间隔）
        actual_frame_count = (min_frame_count + self.frame_interval - 1) // self.frame_interval
        logger.info(f"总帧数={min_frame_count}, 采样后实际处理={actual_frame_count} 帧")

        # 计算目标分辨率
        target_width = int(test_info['width'] * self.scale_factor)
        target_height = int(test_info['height'] * self.scale_factor)
        if self.scale_factor != 1.0:
            logger.info(f"将分辨率缩放至: {target_width}x{target_height}")

        # 打开视频
        test_cap = cv2.VideoCapture(test_video_path)
        ref_cap = cv2.VideoCapture(reference_video_path)

        # 准备结果数据
        results = []

        # 逐帧计算（考虑采样间隔）
        processed_count = 0
        for frame_idx in range(0, min_frame_count, self.frame_interval):
            ret_test, frame_test = test_cap.read()
            ret_ref, frame_ref = ref_cap.read()

            if not ret_test or not ret_ref:
                logger.warning(f"帧 {frame_idx} 读取失败")
                continue

            # 缩放分辨率（如果需要）
            if self.scale_factor != 1.0:
                frame_test = cv2.resize(
                    frame_test,
                    (target_width, target_height),
                    interpolation=cv2.INTER_AREA
                )
                frame_ref = cv2.resize(
                    frame_ref,
                    (target_width, target_height),
                    interpolation=cv2.INTER_AREA
                )

            # 确保尺寸一致
            if frame_test.shape != frame_ref.shape:
                frame_ref = cv2.resize(
                    frame_ref,
                    (frame_test.shape[1], frame_test.shape[0])
                )

            # 计算 PSNR
            psnr = self.psnr_calculator.calculate_psnr(frame_test, frame_ref)

            # 计算时间戳
            timestamp = frame_idx / test_info['fps']

            # 记录结果
            results.append({
                '时间(秒)': round(timestamp, 3),
                '帧号': frame_idx + 1,
                'PSNR值(dB)': round(psnr, 4) if psnr != float('inf') else float('inf')
            })

            processed_count += 1

            # 更新进度
            if progress_callback:
                progress_callback(processed_count, actual_frame_count)

            # 每100帧输出一次进度日志
            if processed_count % 100 == 0:
                logger.info(f"已处理 {processed_count}/{actual_frame_count} 帧")

        # 关闭视频
        test_cap.release()
        ref_cap.release()

        logger.info(f"帧处理完成，共处理 {len(results)} 帧")

        # 转换为DataFrame
        df = pd.DataFrame(results)

        # 计算统计信息
        stats = {
            '总帧数': len(results),
            '平均PSNR值': df['PSNR值(dB)'].mean(),
            '最大PSNR值': df['PSNR值(dB)'].max(),
            '最小PSNR值': df['PSNR值(dB)'].min(),
            '中位数PSNR值': df['PSNR值(dB)'].median(),
            '标准差': df['PSNR值(dB)'].std()
        }

        logger.info("评估统计:")
        for key, value in stats.items():
            logger.info(f"  {key}: {value:.4f}")

        # 检查是否达到输出阈值
        # PSNR 值越小质量越差，所以是小于阈值才输出
        avg_psnr = stats['平均PSNR值']
        if avg_psnr >= self.output_threshold and self.output_threshold > 0:
            logger.info(f"平均PSNR值 ({avg_psnr:.4f} dB) 大于等于输出阈值 ({self.output_threshold} dB)，不输出文件")
            return None

        # 生成输出文件名
        timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")
        test_name = Path(test_video_path).stem
        ref_name = Path(reference_video_path).stem
        output_file = self.output_dir / f"PSNR_Evaluation_{test_name}_vs_{ref_name}_{timestamp_str}.xlsx"

        # 写入Excel文件
        with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
            # 写入帧级结果
            df.to_excel(writer, sheet_name='帧级评估结果', index=False)

            # 写入统计信息
            stats_df = pd.DataFrame.from_dict(stats, orient='index', columns=['值'])
            stats_df.to_excel(writer, sheet_name='统计信息')

            # 写入视频信息
            info_df = pd.DataFrame([
                {'项目': '待评测视频', '文件名': Path(test_video_path).name, **test_info},
                {'项目': '参考视频', '文件名': Path(reference_video_path).name, **ref_info}
            ])
            info_df.to_excel(writer, sheet_name='视频信息', index=False)

        logger.info(f"评估结果已保存到: {output_file}")

        return str(output_file)


def main():
    """主函数 - 命令行界面"""
    parser = argparse.ArgumentParser(
        description='PSNR (Peak Signal-to-Noise Ratio) 视频质量评估工具',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
示例用法:
  # 基本用法
  python psnr_evaluator.py --test video1.mp4 --reference video2.mp4

  # 指定输出目录
  python psnr_evaluator.py --test video1.mp4 --reference video2.mp4 --output ./results

  # 使用性能优化
  python psnr_evaluator.py --test video1.mp4 --reference video2.mp4 --interval 5 --scale 0.25

  # 设置输出阈值 (PSNR 小于此值才输出)
  python psnr_evaluator.py --test video1.mp4 --reference video2.mp4 --threshold 30.0

PSNR 值参考标准:
  - > 40 dB: 优秀，几乎无失真
  - 30-40 dB: 良好，质量较好
  - 25-30 dB: 一般，有一定失真
  - < 25 dB: 较差，失真明显
        '''
    )

    parser.add_argument('--test', type=str, help='待评测视频文件路径')
    parser.add_argument('--reference', type=str, help='标准参考视频文件路径')
    parser.add_argument('--output', type=str, default='./evaluation_results',
                       help='输出目录 (默认: ./evaluation_results)')
    parser.add_argument('--interval', type=int, default=1,
                       help='帧采样间隔 (默认: 1)')
    parser.add_argument('--scale', type=float, default=1.0,
                       help='分辨率缩放因子 (默认: 1.0)')
    parser.add_argument('--threads', type=int, default=1,
                       help='线程数 (默认: 1)')
    parser.add_argument('--threshold', type=float, default=0.0,
                       help='输出阈值，平均PSNR小于此值才输出文件 (默认: 0.0)')

    args = parser.parse_args()

    try:
        evaluator = VideoEvaluator(
            output_dir=args.output,
            frame_interval=args.interval,
            scale_factor=args.scale,
            num_threads=args.threads,
            output_threshold=args.threshold
        )

        result = evaluator.evaluate_videos(args.test, args.reference)

        if result:
            print(f"\n评估完成！结果文件: {result}")
        else:
            print(f"\n评估完成！平均PSNR值达到或超过阈值 {args.threshold} dB，未生成输出文件。")

        sys.exit(0)

    except Exception as e:
        logger.error(f"评估失败: {e}")
        print(f"\n错误: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
