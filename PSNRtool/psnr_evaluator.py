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
from typing import Dict, Any, Tuple
import logging
from datetime import datetime
import argparse
import io
from PIL import Image
import openpyxl
from openpyxl.drawing.image import Image as XLImage
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading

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
                 output_threshold: float = 0.0,
                 include_frames: bool = True,
                 thumbnail_size: int = 120):
        """
        初始化视频评估器

        参数:
            output_dir: 输出目录
            frame_interval: 帧采样间隔（1=每帧都处理，2=每2帧处理1帧，以此类推）
            scale_factor: 分辨率缩放因子（1.0=原始分辨率，0.5=缩小一半，0.25=缩小到1/4）
            num_threads: 线程数（1=单线程，>1=多线程，推荐设置为CPU核心数）
            output_threshold: 输出阈值（平均PSNR值小于此值时才输出文件）
                            PSNR值越大质量越好，建议: 0.0=全部输出, 30.0=输出有问题视频, 25.0=仅输出严重问题
            include_frames: 是否在Excel中包含帧缩略图
            thumbnail_size: 缩略图大小（像素）
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # 自动检测CPU核心数，如果没有指定线程数则使用核心数
        cpu_count = os.cpu_count() or 1
        if num_threads == 1:
            self.num_threads = cpu_count
        else:
            self.num_threads = num_threads

        self.psnr_calculator = PSNRCalculator()
        self.frame_interval = frame_interval
        self.scale_factor = scale_factor
        self.output_threshold = output_threshold
        self.include_frames = include_frames
        self.thumbnail_size = thumbnail_size

        # 用于线程安全的计数器
        self.progress_lock = threading.Lock()
        self.processed_count = 0

        logger.info(f"视频评估器初始化完成，输出目录: {self.output_dir}")
        logger.info(f"CPU核心数: {cpu_count}, 使用线程数: {self.num_threads}")

    @staticmethod
    def _process_single_frame(frame_idx: int, frame_test: np.ndarray, frame_ref: np.ndarray,
                             test_info: Dict[str, Any], scale_factor: float,
                             target_width: int, target_height: int,
                             psnr_calculator: PSNRCalculator,
                             include_frames: bool, thumbnail_size: int) -> Tuple[int, Dict[str, Any]]:
        """
        处理单个帧（用于多线程）

        参数:
            frame_idx: 帧索引
            frame_test: 待评测帧
            frame_ref: 参考帧
            test_info: 视频信息
            scale_factor: 缩放因子
            target_width: 目标宽度
            target_height: 目标高度
            psnr_calculator: PSNR计算器
            include_frames: 是否包含缩略图
            thumbnail_size: 缩略图大小

        返回:
            Tuple[帧索引, 结果字典]
        """
        try:
            # 缩放分辨率（如果需要）
            if scale_factor != 1.0:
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
            psnr = psnr_calculator.calculate_psnr(frame_test, frame_ref)

            # 计算时间戳
            timestamp = frame_idx / test_info['fps']

            # 生成缩略图（如果需要）
            result = {
                '时间(秒)': round(timestamp, 3),
                '帧号': frame_idx + 1,
                'PSNR值(dB)': round(psnr, 4) if psnr != float('inf') else float('inf')
            }

            if include_frames:
                # 缩略图生成
                thumbnail = cv2.resize(frame_test, (thumbnail_size, thumbnail_size),
                                     interpolation=cv2.INTER_AREA)
                thumbnail_rgb = cv2.cvtColor(thumbnail, cv2.COLOR_BGR2RGB)
                pil_image = Image.fromarray(thumbnail_rgb)
                img_byte_arr = io.BytesIO()
                pil_image.save(img_byte_arr, format='PNG')
                result['待评测帧'] = img_byte_arr.getvalue()

                thumbnail_ref = cv2.resize(frame_ref, (thumbnail_size, thumbnail_size),
                                         interpolation=cv2.INTER_AREA)
                thumbnail_ref_rgb = cv2.cvtColor(thumbnail_ref, cv2.COLOR_BGR2RGB)
                pil_image_ref = Image.fromarray(thumbnail_ref_rgb)
                img_byte_arr_ref = io.BytesIO()
                pil_image_ref.save(img_byte_arr_ref, format='PNG')
                result['参考帧'] = img_byte_arr_ref.getvalue()

            return (frame_idx, result)

        except Exception as e:
            logger.error(f"处理帧 {frame_idx} 时出错: {e}")
            return (frame_idx, None)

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

    def frame_to_thumbnail(self, frame: np.ndarray, size: int = 120) -> bytes:
        """
        将帧转换为缩略图字节

        参数:
            frame: OpenCV 图像 (BGR)
            size: 缩略图大小

        返回:
            bytes: PNG 格式的缩略图字节数据
        """
        # 调整大小
        thumbnail = cv2.resize(frame, (size, size), interpolation=cv2.INTER_AREA)

        # 转换为 RGB
        thumbnail_rgb = cv2.cvtColor(thumbnail, cv2.COLOR_BGR2RGB)

        # 转换为 PIL Image
        pil_image = Image.fromarray(thumbnail_rgb)

        # 保存为 PNG 字节
        img_byte_arr = io.BytesIO()
        pil_image.save(img_byte_arr, format='PNG')
        img_byte_arr = img_byte_arr.getvalue()

        return img_byte_arr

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

        # 重置进度计数器
        self.processed_count = 0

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
        results = {}
        frame_indices = list(range(0, min_frame_count, self.frame_interval))

        logger.info(f"使用多线程处理，线程数: {self.num_threads}")

        # 使用多线程并行处理帧
        if self.num_threads > 1:
            # 准备帧数据
            frame_data = []
            for frame_idx in frame_indices:
                # 定位到指定帧
                test_cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
                ref_cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)

                ret_test, frame_test = test_cap.read()
                ret_ref, frame_ref = ref_cap.read()

                if not ret_test or not ret_ref:
                    logger.warning(f"帧 {frame_idx} 读取失败")
                    continue

                frame_data.append((frame_idx, frame_test, frame_ref))

            # 使用线程池并行处理
            with ThreadPoolExecutor(max_workers=self.num_threads) as executor:
                # 提交所有任务
                futures = {
                    executor.submit(
                        self._process_single_frame,
                        frame_idx,
                        frame_test,
                        frame_ref,
                        test_info,
                        self.scale_factor,
                        target_width,
                        target_height,
                        self.psnr_calculator,
                        self.include_frames,
                        self.thumbnail_size
                    ): frame_idx
                    for frame_idx, frame_test, frame_ref in frame_data
                }

                # 收集结果
                for future in as_completed(futures):
                    frame_idx, result = future.result()

                    if result is not None:
                        results[frame_idx] = result

                    # 更新进度
                    with self.progress_lock:
                        self.processed_count += 1
                        if progress_callback:
                            progress_callback(self.processed_count, len(frame_indices))

                        # 每100帧输出一次进度日志
                        if self.processed_count % 100 == 0:
                            logger.info(f"已处理 {self.processed_count}/{len(frame_indices)} 帧")
        else:
            # 单线程模式（保持原有逻辑）
            for frame_idx in frame_indices:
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

                # 生成缩略图（如果需要）
                result = {
                    '时间(秒)': round(timestamp, 3),
                    '帧号': frame_idx + 1,
                    'PSNR值(dB)': round(psnr, 4) if psnr != float('inf') else float('inf')
                }

                if self.include_frames:
                    test_thumbnail = self.frame_to_thumbnail(frame_test, self.thumbnail_size)
                    ref_thumbnail = self.frame_to_thumbnail(frame_ref, self.thumbnail_size)
                    result['待评测帧'] = test_thumbnail
                    result['参考帧'] = ref_thumbnail

                results[frame_idx] = result
                self.processed_count += 1

                # 更新进度
                if progress_callback:
                    progress_callback(self.processed_count, len(frame_indices))

                # 每100帧输出一次进度日志
                if self.processed_count % 100 == 0:
                    logger.info(f"已处理 {self.processed_count}/{len(frame_indices)} 帧")

        # 关闭视频
        test_cap.release()
        ref_cap.release()

        logger.info(f"帧处理完成，共处理 {len(results)} 帧")

        # 按帧索引排序并转换为列表
        sorted_results = [results[idx] for idx in sorted(results.keys())]

        # 转换为DataFrame
        df = pd.DataFrame(sorted_results)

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
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "帧级评估结果"

        # 写入表头
        headers = list(df.columns)
        for col_idx, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col_idx, value=header)
            cell.font = openpyxl.styles.Font(bold=True)

        # 写入数据
        for row_idx, row_data in enumerate(sorted_results, 2):
            for col_idx, header in enumerate(headers, 1):
                value = row_data[header]

                # 如果是图片字节，先写入占位符
                if isinstance(value, bytes):
                    ws.cell(row=row_idx, column=col_idx, value="[图片]")
                else:
                    ws.cell(row=row_idx, column=col_idx, value=value)

        # 调整列宽
        ws.column_dimensions['A'].width = 12  # 时间(秒)
        ws.column_dimensions['B'].width = 10  # 帧号
        ws.column_dimensions['C'].width = 15  # PSNR值

        if self.include_frames:
            # 设置图片列的列宽和行高
            ws.column_dimensions['D'].width = 15  # 待评测帧
            ws.column_dimensions['E'].width = 15  # 参考帧

            # 插入图片
            for row_idx, row_data in enumerate(sorted_results, 2):
                # 待评测帧
                if '待评测帧' in row_data and row_data['待评测帧']:
                    img = XLImage(io.BytesIO(row_data['待评测帧']))
                    img.width = self.thumbnail_size
                    img.height = self.thumbnail_size
                    img.anchor = f'D{row_idx}'
                    ws.add_image(img)
                    ws.row_dimensions[row_idx].height = 100

                # 参考帧
                if '参考帧' in row_data and row_data['参考帧']:
                    img = XLImage(io.BytesIO(row_data['参考帧']))
                    img.width = self.thumbnail_size
                    img.height = self.thumbnail_size
                    img.anchor = f'E{row_idx}'
                    ws.add_image(img)
                    if ws.row_dimensions[row_idx].height < 100:
                        ws.row_dimensions[row_idx].height = 100

        # 写入统计信息工作表
        ws_stats = wb.create_sheet("统计信息")
        for row_idx, (key, value) in enumerate(stats.items(), 1):
            ws_stats.cell(row=row_idx, column=1, value=key)
            # 确保值可以被Excel正确写入
            if isinstance(value, (int, np.integer)):
                ws_stats.cell(row=row_idx, column=2, value=int(value))
            elif isinstance(value, (float, np.floating)):
                # 处理inf值
                if np.isinf(value):
                    ws_stats.cell(row=row_idx, column=2, value='∞')
                else:
                    ws_stats.cell(row=row_idx, column=2, value=round(float(value), 4))
            else:
                ws_stats.cell(row=row_idx, column=2, value=value)

        # 写入视频信息工作表
        ws_info = wb.create_sheet("视频信息")

        # 写入表头
        ws_info.cell(row=1, column=1, value='项目')
        ws_info.cell(row=1, column=2, value='属性')
        ws_info.cell(row=1, column=3, value='值')

        # 待评测视频信息
        row_idx = 2
        ws_info.cell(row=row_idx, column=1, value='待评测视频')
        ws_info.cell(row=row_idx, column=2, value='文件名')
        ws_info.cell(row=row_idx, column=3, value=Path(test_video_path).name)

        for key, value in test_info.items():
            row_idx += 1
            ws_info.cell(row=row_idx, column=1, value='')
            ws_info.cell(row=row_idx, column=2, value=key)
            ws_info.cell(row=row_idx, column=3, value=round(value, 2) if isinstance(value, float) else int(value) if isinstance(value, (int, np.integer)) else value)

        # 参考视频信息
        row_idx += 1
        ws_info.cell(row=row_idx, column=1, value='参考视频')
        ws_info.cell(row=row_idx, column=2, value='文件名')
        ws_info.cell(row=row_idx, column=3, value=Path(reference_video_path).name)

        for key, value in ref_info.items():
            row_idx += 1
            ws_info.cell(row=row_idx, column=1, value='')
            ws_info.cell(row=row_idx, column=2, value=key)
            ws_info.cell(row=row_idx, column=3, value=round(value, 2) if isinstance(value, float) else int(value) if isinstance(value, (int, np.integer)) else value)

        # 保存文件
        wb.save(output_file)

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
    parser.add_argument('--threads', type=int, default=0,
                       help='线程数 (默认: 0=自动检测CPU核心数, 1=单线程, >1=多线程)')
    parser.add_argument('--threshold', type=float, default=0.0,
                       help='输出阈值，平均PSNR小于此值才输出文件 (默认: 0.0)')
    parser.add_argument('--no-frames', action='store_true',
                       help='不在Excel中包含帧缩略图')

    args = parser.parse_args()

    try:
        evaluator = VideoEvaluator(
            output_dir=args.output,
            frame_interval=args.interval,
            scale_factor=args.scale,
            num_threads=args.threads,
            output_threshold=args.threshold,
            include_frames=not args.no_frames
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
