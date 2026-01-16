#!/usr/bin/env python3
"""
ΔE*00 (CIE 2000) 颜色差异评估工具
Delta E 2000 Color Difference Evaluation Tool

支持Windows和Ubuntu平台，用于评估两个视频之间的颜色差异。
"""

import sys
import os
import cv2
import numpy as np
import pandas as pd
from pathlib import Path
from typing import Tuple, List, Dict, Any
import logging
from datetime import datetime
import argparse

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class DeltaE2000Calculator:
    """ΔE*00 颜色差异计算器"""
    
    def __init__(self):
        pass
    
    def rgb_to_lab(self, rgb: np.ndarray) -> np.ndarray:
        """
        RGB转CIELAB色彩空间
        
        参数:
            rgb: RGB图像，shape为(H, W, 3)，值域[0, 255]
            
        返回:
            lab: LAB图像，shape为(H, W, 3)
        """
        # 转换为float并归一化到0-1
        rgb_float = rgb.astype(np.float32) / 255.0
        
        # 使用OpenCV的BGR转LAB（注意OpenCV使用BGR顺序）
        bgr = cv2.cvtColor(rgb_float, cv2.COLOR_RGB2BGR)
        lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB)
        
        return lab
    
    def delta_e_2000(self, lab1: np.ndarray, lab2: np.ndarray) -> float:
        """
        计算ΔE*00 (CIE 2000) 颜色差异
        
        参数:
            lab1: 第一个LAB颜色，shape为(3,)或(H, W, 3)
            lab2: 第二个LAB颜色，shape为(3,)或(H, W, 3)
            
        返回:
            de: ΔE*00值
        """
        # 处理单像素和多像素情况
        if lab1.ndim == 1 and lab2.ndim == 1:
            # 单像素计算
            return self._delta_e_2000_single(lab1, lab2)
        elif lab1.ndim == 3 and lab2.ndim == 3:
            # 图像级别计算 - 计算每个像素的平均ΔE
            h, w = lab1.shape[:2]
            lab1_flat = lab1.reshape(-1, 3)
            lab2_flat = lab2.reshape(-1, 3)
            
            # 批量计算
            de_values = np.array([
                self._delta_e_2000_single(lab1_flat[i], lab2_flat[i])
                for i in range(lab1_flat.shape[0])
            ])
            
            return np.mean(de_values)
        else:
            raise ValueError("不支持的输入维度")
    
    def _delta_e_2000_single(self, lab1: np.ndarray, lab2: np.ndarray) -> float:
        """计算单对LAB颜色的ΔE*00"""
        L1, a1, b1 = lab1[0], lab1[1], lab1[2]
        L2, a2, b2 = lab2[0], lab2[1], lab2[2]
        
        # 计算CIELAB坐标
        C1 = np.sqrt(a1**2 + b1**2)
        C2 = np.sqrt(a2**2 + b2**2)
        C_avg = (C1 + C2) / 2
        
        # 计算G参数
        G = 0.5 * (1 - np.sqrt(C_avg**7 / (C_avg**7 + 25**7)))
        
        # 修正a值
        a1_prime = a1 * (1 + G)
        a2_prime = a2 * (1 + G)
        
        # 修正C值
        C1_prime = np.sqrt(a1_prime**2 + b1**2)
        C2_prime = np.sqrt(a2_prime**2 + b2**2)
        C_avg_prime = (C1_prime + C2_prime) / 2
        
        # 计算h值（色相角）
        def compute_h(a, b):
            h = np.degrees(np.arctan2(b, a))
            if h < 0:
                h += 360
            return h
        
        h1_prime = compute_h(a1_prime, b1)
        h2_prime = compute_h(a2_prime, b2)
        
        # 计算平均h
        if abs(h1_prime - h2_prime) > 180:
            if h1_prime + h2_prime < 360:
                H_avg_prime = (h1_prime + h2_prime + 360) / 2
            else:
                H_avg_prime = (h1_prime + h2_prime - 360) / 2
        else:
            H_avg_prime = (h1_prime + h2_prime) / 2
        
        # 计算T参数
        T = 1 - 0.17 * np.cos(np.deg2rad(H_avg_prime - 30)) + \
            0.24 * np.cos(2 * np.deg2rad(H_avg_prime)) + \
            0.32 * np.cos(3 * np.deg2rad(H_avg_prime + 6)) - \
            0.20 * np.cos(4 * np.deg2rad(H_avg_prime - 63))
        
        # 计算ΔL', ΔC', ΔH'
        delta_L_prime = L2 - L1
        delta_C_prime = C2_prime - C1_prime
        
        # 计算ΔH'
        if abs(h1_prime - h2_prime) <= 180:
            delta_H_prime = h2_prime - h1_prime
        else:
            if h2_prime - h1_prime > 180:
                delta_H_prime = h2_prime - h1_prime - 360
            else:
                delta_H_prime = h2_prime - h1_prime + 360
        
        delta_H_prime = 2 * np.sqrt(C1_prime * C2_prime) * np.sin(np.deg2rad(delta_H_prime / 2))
        
        # 计算修正因子
        S_L = 1 + (0.015 * (L1 + L2 - 50)**2) / np.sqrt(20 + (L1 + L2 - 50)**2)
        S_C = 1 + 0.045 * C_avg_prime
        S_H = 1 + 0.015 * C_avg_prime * T
        
        # 计算旋转因子
        delta_theta = 30 * np.exp(-((H_avg_prime - 275) / 25)**2)
        R_C = 2 * np.sqrt(C_avg_prime**7 / (C_avg_prime**7 + 25**7))
        R_T = -np.sin(2 * np.deg2rad(delta_theta)) * R_C
        
        # 权重参数
        k_L = k_C = k_H = 1
        
        # 计算ΔE*00
        de = np.sqrt(
            (delta_L_prime / (k_L * S_L))**2 +
            (delta_C_prime / (k_C * S_C))**2 +
            (delta_H_prime / (k_H * S_H))**2 +
            R_T * (delta_C_prime / (k_C * S_C)) * (delta_H_prime / (k_H * S_H))
        )
        
        return de


class VideoEvaluator:
    """视频评估器"""
    
    def __init__(self, output_dir: str = "./evaluation_results"):
        """
        初始化视频评估器
        
        参数:
            output_dir: 输出目录
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        self.delta_e_calculator = DeltaE2000Calculator()
        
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
    
    def evaluate_videos(self, test_video_path: str, reference_video_path: str) -> str:
        """
        评估两个视频的颜色差异
        
        参数:
            test_video_path: 待评测视频路径
            reference_video_path: 标准参考视频路径
            
        返回:
            str: 输出Excel文件路径
        """
        logger.info(f"开始评估视频:")
        logger.info(f"  待评测视频: {test_video_path}")
        logger.info(f"  参考视频: {reference_video_path}")
        
        # 获取视频信息
        test_info = self.get_video_info(test_video_path)
        ref_info = self.get_video_info(reference_video_path)
        
        logger.info(f"待评测视频信息: 帧数={test_info['frame_count']}, "
                   f"FPS={test_info['fps']:.2f}, 时长={test_info['duration']:.2f}s")
        logger.info(f"参考视频信息: 帧数={ref_info['frame_count']}, "
                   f"FPS={ref_info['fps']:.2f}, 时长={ref_info['duration']:.2f}s")
        
        # 确定最小帧数
        min_frame_count = min(test_info['frame_count'], ref_info['frame_count'])
        logger.info(f"以较短视频为准，评估 {min_frame_count} 帧")
        
        # 打开视频
        test_cap = cv2.VideoCapture(test_video_path)
        ref_cap = cv2.VideoCapture(reference_video_path)
        
        # 准备结果数据
        results = []
        
        # 逐帧计算
        for frame_idx in range(min_frame_count):
            ret_test, frame_test = test_cap.read()
            ret_ref, frame_ref = ref_cap.read()
            
            if not ret_test or not ret_ref:
                logger.warning(f"帧 {frame_idx} 读取失败")
                continue
            
            # 转换为RGB
            frame_test_rgb = cv2.cvtColor(frame_test, cv2.COLOR_BGR2RGB)
            frame_ref_rgb = cv2.cvtColor(frame_ref, cv2.COLOR_BGR2RGB)
            
            # 确保尺寸一致
            if frame_test_rgb.shape != frame_ref_rgb.shape:
                frame_ref_rgb = cv2.resize(
                    frame_ref_rgb, 
                    (frame_test_rgb.shape[1], frame_test_rgb.shape[0])
                )
            
            # 转换为LAB空间
            lab_test = self.delta_e_calculator.rgb_to_lab(frame_test_rgb)
            lab_ref = self.delta_e_calculator.rgb_to_lab(frame_ref_rgb)
            
            # 计算ΔE*00
            delta_e = self.delta_e_calculator.delta_e_2000(lab_test, lab_ref)
            
            # 计算时间戳
            timestamp = frame_idx / test_info['fps']
            
            # 记录结果
            results.append({
                '时间(秒)': round(timestamp, 3),
                '帧号': frame_idx + 1,
                'ΔE*00值': round(delta_e, 4)
            })
            
            # 每100帧输出一次进度
            if (frame_idx + 1) % 100 == 0:
                logger.info(f"已处理 {frame_idx + 1}/{min_frame_count} 帧")
        
        # 关闭视频
        test_cap.release()
        ref_cap.release()
        
        logger.info(f"帧处理完成，共处理 {len(results)} 帧")
        
        # 转换为DataFrame
        df = pd.DataFrame(results)
        
        # 计算统计信息
        stats = {
            '总帧数': len(results),
            '平均ΔE*00值': df['ΔE*00值'].mean(),
            '最大ΔE*00值': df['ΔE*00值'].max(),
            '最小ΔE*00值': df['ΔE*00值'].min(),
            '中位数ΔE*00值': df['ΔE*00值'].median(),
            '标准差': df['ΔE*00值'].std()
        }
        
        logger.info("评估统计:")
        for key, value in stats.items():
            logger.info(f"  {key}: {value:.4f}")
        
        # 生成输出文件名
        timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")
        test_name = Path(test_video_path).stem
        ref_name = Path(reference_video_path).stem
        output_file = self.output_dir / f"DeltaE00_Evaluation_{test_name}_vs_{ref_name}_{timestamp_str}.xlsx"
        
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
        description='ΔE*00 (CIE 2000) 颜色差异评估工具',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
示例用法:
  # 基本用法
  python delta_e_2000_evaluator.py --test video1.mp4 --reference video2.mp4
  
  # 指定输出目录
  python delta_e_2000_evaluator.py --test video1.mp4 --reference video2.mp4 --output ./results
  
  # GUI模式（需要GUI模块）
  python delta_e_2000_evaluator.py --gui
        '''
    )
    
    parser.add_argument('--test', type=str, help='待评测视频文件路径')
    parser.add_argument('--reference', type=str, help='标准参考视频文件路径')
    parser.add_argument('--output', type=str, default='./evaluation_results', 
                       help='输出目录 (默认: ./evaluation_results)')
    parser.add_argument('--gui', action='store_true', help='启动GUI界面')
    
    args = parser.parse_args()
    
    if args.gui:
        # GUI模式
        try:
            from delta_e_2000_gui import DeltaEGUI
            app = DeltaEGUI(output_dir=args.output)
            app.run()
        except ImportError as e:
            logger.error(f"GUI模式启动失败: {e}")
            logger.error("请确保已安装必要的GUI库 (tkinter)")
            sys.exit(1)
    else:
        # 命令行模式
        if not args.test or not args.reference:
            parser.print_help()
            logger.error("错误: 命令行模式需要指定 --test 和 --reference 参数")
            sys.exit(1)
        
        # 验证文件存在
        if not Path(args.test).exists():
            logger.error(f"错误: 待评测视频文件不存在: {args.test}")
            sys.exit(1)
        
        if not Path(args.reference).exists():
            logger.error(f"错误: 参考视频文件不存在: {args.reference}")
            sys.exit(1)
        
        # 执行评估
        try:
            evaluator = VideoEvaluator(output_dir=args.output)
            output_file = evaluator.evaluate_videos(args.test, args.reference)
            
            print("\n" + "="*60)
            print("✓ 评估完成!")
            print(f"✓ 结果文件: {output_file}")
            print("="*60 + "\n")
            
        except Exception as e:
            logger.error(f"评估失败: {e}")
            sys.exit(1)


if __name__ == "__main__":
    main()
