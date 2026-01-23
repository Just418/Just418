#!/usr/bin/env python3
"""
ΔE*00 (CIE 2000) 颜色差异评估工具
Delta E 2000 Color Difference Evaluation Tool

支持Windows和Ubuntu平台，用于评估两个视频之间的颜色差异。
"""

import sys
import os

# 配置NumPy多线程（必须在导入numpy之前设置）
# 获取CPU核心数，保留1个核心给系统
cpu_count = os.cpu_count()
if cpu_count:
    NUMPY_THREADS = max(1, cpu_count - 1)  # 至少保留1个线程
else:
    NUMPY_THREADS = 4  # 默认4线程

# 设置环境变量
os.environ['OMP_NUM_THREADS'] = str(NUMPY_THREADS)
os.environ['OPENBLAS_NUM_THREADS'] = str(NUMPY_THREADS)
os.environ['MKL_NUM_THREADS'] = str(NUMPY_THREADS)
os.environ['VECLIB_MAXIMUM_THREADS'] = str(NUMPY_THREADS)
os.environ['NUMEXPR_NUM_THREADS'] = str(NUMPY_THREADS)

import cv2
import numpy as np
import pandas as pd
from pathlib import Path
from typing import Tuple, List, Dict, Any, Optional
import logging
from datetime import datetime
import argparse
import io
import base64
from PIL import Image
import openpyxl
from openpyxl.drawing.image import Image as XLImage

# 配置日志 - 固定写到 C 盘根目录
import platform
if platform.system() == 'Windows':
    log_dir = Path("C:/AIHDR_Tools/logs")
else:
    log_dir = Path(__file__).parent.parent / "logs"
    
log_dir.mkdir(parents=True, exist_ok=True)
log_file = log_dir / f"delta_e_evaluator_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"

# 配置日志输出到文件和控制台
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

# 防止重复添加handler
if not logger.handlers:
    # 文件handler
    file_handler = logging.FileHandler(log_file, encoding='utf-8')
    file_handler.setLevel(logging.INFO)
    file_formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
    file_handler.setFormatter(file_formatter)
    logger.addHandler(file_handler)

    # 控制台handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
    console_handler.setFormatter(console_formatter)
    logger.addHandler(console_handler)

logger.info(f"日志文件: {log_file}")

# 输出NumPy多线程配置信息
logger.info(f"CPU核心数: {cpu_count}")
logger.info(f"NumPy线程数: {NUMPY_THREADS}")
logger.info(f"OMP_NUM_THREADS: {os.environ.get('OMP_NUM_THREADS')}")
logger.info(f"MKL_NUM_THREADS: {os.environ.get('MKL_NUM_THREADS')}")
logger.info(f"NumPy版本: {np.__version__}")
# 检查NumPy使用的BLAS库
try:
    config = np.__config__.show()
    if 'mkl' in config.lower():
        logger.info("NumPy使用MKL加速库")
    elif 'openblas' in config.lower():
        logger.info("NumPy使用OpenBLAS加速库")
    elif 'blas' in config.lower():
        logger.info("NumPy使用BLAS加速库")
    else:
        logger.info("NumPy未检测到BLAS加速库，性能可能受限")
except:
    logger.info("无法检测NumPy BLAS库")

# 尝试导入GPU加速库
try:
    import torch
    GPU_AVAILABLE = torch.cuda.is_available()
    if GPU_AVAILABLE:
        logger.info(f"✓ GPU加速已启用: {torch.cuda.get_device_name(0)}")
    else:
        logger.info("⚠ GPU不可用，将使用CPU计算")
except ImportError:
    GPU_AVAILABLE = False
    logger.info("⚠ PyTorch未安装，将使用CPU计算")


class DeltaE2000Calculator:
    """ΔE*00 颜色差异计算器"""

    def __init__(self, use_gpu: bool = True):
        """
        初始化ΔE*00计算器

        参数:
            use_gpu: 是否尝试使用GPU加速
        """
        self.use_gpu = use_gpu and GPU_AVAILABLE
        if self.use_gpu:
            import torch
            self.device = torch.device('cuda')
            logger.info("✓ ΔE*00计算器使用GPU加速")
        else:
            self.device = None  # CPU模式不需要device
            logger.info("⚠ ΔE*00计算器使用CPU")
            
            # 尝试在运行时设置MKL线程数
            try:
                import mkl
                mkl.set_num_threads(NUMPY_THREADS)
                logger.info(f"✓ MKL线程数已设置为: {NUMPY_THREADS}")
            except ImportError:
                try:
                    # 尝试使用numpy的线程API
                    import numpy as np
                    if hasattr(np, 'set_num_threads'):
                        np.set_num_threads(NUMPY_THREADS)
                        logger.info(f"✓ NumPy线程数已设置为: {NUMPY_THREADS}")
                except Exception as e:
                    logger.warning(f"⚠ 无法设置线程数: {e}")
    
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
    
    def delta_e_2000(self, lab1: np.ndarray, lab2: np.ndarray, mode: str = 'mean', num_workers: int = 1) -> dict:
        """
        计算ΔE*00 (CIE 2000) 颜色差异

        参数:
            lab1: 第一个LAB颜色，shape为(3,)或(H, W, 3)
            lab2: 第二个LAB颜色，shape为(3,)或(H, W, 3)
            mode: 计算模式
                  'mean': 返回所有像素的平均ΔE（默认）
                  'detailed': 返回详细统计信息（包括平均值、最大值、中位数等）
                  'full': 返回统计信息和完整的ΔE值矩阵（用于生成标注图）
            num_workers: 保留参数，但不使用（在更高层级做多线程分组）

        返回:
            根据mode不同：
            - 'mean': float, 平均ΔE*00值
            - 'detailed': dict, 包含各种统计信息
            - 'full': dict, 包含各种统计信息和完整的ΔE值矩阵
        """
        # 处理单像素和多像素情况
        if lab1.ndim == 1 and lab2.ndim == 1:
            # 单像素计算
            de = self._delta_e_2000_single(lab1, lab2)
            if mode == 'mean':
                return de
            elif mode == 'detailed' or mode == 'full':
                return {'mean': de, 'max': de, 'min': de, 'median': de, 'std': 0, 'de_matrix': np.array([de])}
        elif lab1.ndim == 3 and lab2.ndim == 3:
            # 图像级别计算 - 使用GPU或向量化CPU计算
            h, w = lab1.shape[:2]

            # 如果可用GPU且需要完整矩阵，使用GPU加速
            if self.use_gpu and mode == 'full':
                de_matrix = self._delta_e_2000_gpu(lab1, lab2)
            else:
                # 使用CPU向量化计算
                de_matrix = self._delta_e_2000_vectorized(lab1, lab2)

            de_values = de_matrix.flatten()

            if mode == 'mean':
                return float(np.mean(de_values))
            elif mode == 'detailed':
                return {
                    'mean': float(np.mean(de_values)),
                    'max': float(np.max(de_values)),
                    'min': float(np.min(de_values)),
                    'median': float(np.median(de_values)),
                    'std': float(np.std(de_values))
                }
            elif mode == 'full':
                return {
                    'mean': float(np.mean(de_values)),
                    'max': float(np.max(de_values)),
                    'min': float(np.min(de_values)),
                    'median': float(np.median(de_values)),
                    'std': float(np.std(de_values)),
                    'de_matrix': de_matrix
                }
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

    def _delta_e_2000_vectorized(self, lab1: np.ndarray, lab2: np.ndarray) -> np.ndarray:
        """
        使用NumPy向量化计算所有像素的ΔE*00（CPU优化）

        参数:
            lab1: 第一个LAB图像，shape为(H, W, 3)
            lab2: 第二个LAB图像，shape为(H, W, 3)

        返回:
            ΔE*00矩阵，shape为(H, W)
        """
        # 提取各通道
        L1, a1, b1 = lab1[:, :, 0], lab1[:, :, 1], lab1[:, :, 2]
        L2, a2, b2 = lab2[:, :, 0], lab2[:, :, 1], lab2[:, :, 2]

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
        h1_prime = np.degrees(np.arctan2(b1, a1_prime))
        h1_prime = np.where(h1_prime < 0, h1_prime + 360, h1_prime)

        h2_prime = np.degrees(np.arctan2(b2, a2_prime))
        h2_prime = np.where(h2_prime < 0, h2_prime + 360, h2_prime)

        # 计算平均h
        H_avg_prime = np.where(
            abs(h1_prime - h2_prime) <= 180,
            (h1_prime + h2_prime) / 2,
            np.where(
                h1_prime + h2_prime < 360,
                (h1_prime + h2_prime + 360) / 2,
                (h1_prime + h2_prime - 360) / 2
            )
        )

        # 计算T参数
        T = (1 - 0.17 * np.cos(np.deg2rad(H_avg_prime - 30)) +
              0.24 * np.cos(2 * np.deg2rad(H_avg_prime)) +
              0.32 * np.cos(3 * np.deg2rad(H_avg_prime + 6)) -
              0.20 * np.cos(4 * np.deg2rad(H_avg_prime - 63)))

        # 计算ΔL', ΔC', ΔH'
        delta_L_prime = L2 - L1
        delta_C_prime = C2_prime - C1_prime

        # 计算ΔH'
        delta_H_prime = np.where(
            abs(h1_prime - h2_prime) <= 180,
            h2_prime - h1_prime,
            np.where(
                h2_prime - h1_prime > 180,
                h2_prime - h1_prime - 360,
                h2_prime - h1_prime + 360
            )
        )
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

    def _delta_e_2000_gpu(self, lab1: np.ndarray, lab2: np.ndarray) -> np.ndarray:
        """
        使用PyTorch GPU加速计算所有像素的ΔE*00

        参数:
            lab1: 第一个LAB图像，shape为(H, W, 3)
            lab2: 第二个LAB图像，shape为(H, W, 3)

        返回:
            ΔE*00矩阵，shape为(H, W)
        """
        import torch

        # 转换到GPU
        lab1_gpu = torch.from_numpy(lab1).float().to(self.device)
        lab2_gpu = torch.from_numpy(lab2).float().to(self.device)

        # 提取各通道
        L1, a1, b1 = lab1_gpu[:, :, 0], lab1_gpu[:, :, 1], lab1_gpu[:, :, 2]
        L2, a2, b2 = lab2_gpu[:, :, 0], lab2_gpu[:, :, 1], lab2_gpu[:, :, 2]

        # 计算CIELAB坐标
        C1 = torch.sqrt(a1**2 + b1**2)
        C2 = torch.sqrt(a2**2 + b2**2)
        C_avg = (C1 + C2) / 2

        # 计算G参数
        G = 0.5 * (1 - torch.sqrt(C_avg**7 / (C_avg**7 + 25**7)))

        # 修正a值
        a1_prime = a1 * (1 + G)
        a2_prime = a2 * (1 + G)

        # 修正C值
        C1_prime = torch.sqrt(a1_prime**2 + b1**2)
        C2_prime = torch.sqrt(a2_prime**2 + b2**2)
        C_avg_prime = (C1_prime + C2_prime) / 2

        # 计算h值（色相角）
        import math
        h1_prime = torch.atan2(b1, a1_prime) * 180.0 / math.pi
        h1_prime = torch.where(h1_prime < 0, h1_prime + 360, h1_prime)

        h2_prime = torch.atan2(b2, a2_prime) * 180.0 / math.pi
        h2_prime = torch.where(h2_prime < 0, h2_prime + 360, h2_prime)

        # 计算平均h
        H_avg_prime = torch.where(
            torch.abs(h1_prime - h2_prime) <= 180,
            (h1_prime + h2_prime) / 2,
            torch.where(
                h1_prime + h2_prime < 360,
                (h1_prime + h2_prime + 360) / 2,
                (h1_prime + h2_prime - 360) / 2
            )
        )

        # 计算T参数
        import math
        deg2rad = math.pi / 180.0
        T = (1 - 0.17 * torch.cos((H_avg_prime - 30) * deg2rad) +
              0.24 * torch.cos(2 * H_avg_prime * deg2rad) +
              0.32 * torch.cos(3 * (H_avg_prime + 6) * deg2rad) -
              0.20 * torch.cos(4 * (H_avg_prime - 63) * deg2rad))

        # 计算ΔL', ΔC', ΔH'
        delta_L_prime = L2 - L1
        delta_C_prime = C2_prime - C1_prime

        # 计算ΔH'
        delta_H_prime = torch.where(
            torch.abs(h1_prime - h2_prime) <= 180,
            h2_prime - h1_prime,
            torch.where(
                h2_prime - h1_prime > 180,
                h2_prime - h1_prime - 360,
                h2_prime - h1_prime + 360
            )
        )
        import math
        deg2rad = math.pi / 180.0
        delta_H_prime = 2 * torch.sqrt(C1_prime * C2_prime) * torch.sin((delta_H_prime / 2) * deg2rad)

        # 计算修正因子
        S_L = 1 + (0.015 * (L1 + L2 - 50)**2) / torch.sqrt(20 + (L1 + L2 - 50)**2)
        S_C = 1 + 0.045 * C_avg_prime
        S_H = 1 + 0.015 * C_avg_prime * T

        # 计算旋转因子
        delta_theta = 30 * torch.exp(-((H_avg_prime - 275) / 25)**2)
        R_C = 2 * torch.sqrt(C_avg_prime**7 / (C_avg_prime**7 + 25**7))
        import math
        deg2rad = math.pi / 180.0
        R_T = -torch.sin(2 * delta_theta * deg2rad) * R_C

        # 权重参数
        k_L = k_C = k_H = 1

        # 计算ΔE*00
        de = torch.sqrt(
            (delta_L_prime / (k_L * S_L))**2 +
            (delta_C_prime / (k_C * S_C))**2 +
            (delta_H_prime / (k_H * S_H))**2 +
            R_T * (delta_C_prime / (k_C * S_C)) * (delta_H_prime / (k_H * S_H))
        )

        # 转换回CPU
        return de.cpu().numpy()


class VideoEvaluator:
    """视频评估器"""

    def __init__(self, output_dir: str = "./evaluation_results",
                 frame_interval: int = 1,
                 scale_factor: float = 1.0,
                 num_threads: int = 1,
                 batch_size: int = 5,
                 output_threshold: float = 0.0,
                 include_frames: bool = True,
                 max_excel_size_mb: float = 100.0,
                 use_gpu: bool = True):
        """
        初始化视频评估器

        参数:
            output_dir: 输出目录
            frame_interval: 帧采样间隔（1=每帧都处理，2=每2帧处理1帧，以此类推）
            scale_factor: 分辨率缩放因子（1.0=原始分辨率，0.5=缩小一半，0.25=缩小到1/4）
            num_threads: 线程数（1=单线程，>1=多线程）
            batch_size: 每批处理的帧数（默认5帧，越小响应越快，但总批次会增多）
            output_threshold: 输出阈值（平均ΔE*00值大于此值时才输出文件）
                            建议: 0.0=全部输出, 3.0=输出有问题视频, 5.0=仅输出严重问题
            include_frames: 是否在Excel中包含帧图片（使用原始分辨率）
            max_excel_size_mb: Excel文件最大大小（MB），超过后新建文件，默认100MB
            use_gpu: 是否使用GPU加速（需要安装PyTorch和CUDA）
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self.delta_e_calculator = DeltaE2000Calculator(use_gpu=use_gpu)
        self.frame_interval = frame_interval
        self.scale_factor = scale_factor
        self.num_threads = num_threads
        self.batch_size = batch_size
        self.output_threshold = output_threshold
        self.include_frames = include_frames
        self.max_excel_size_mb = max_excel_size_mb
        self.max_excel_size_bytes = max_excel_size_mb * 1024 * 1024
        self.use_gpu = use_gpu

        logger.info(f"视频评估器初始化完成，输出目录: {self.output_dir}")
        logger.info(f"Excel最大文件大小: {max_excel_size_mb} MB")
        if use_gpu:
            logger.info(f"GPU加速: {'启用' if self.delta_e_calculator.use_gpu else '未启用（PyTorch/CUDA不可用）'}")
    
    def get_video_info(self, video_path: str) -> Dict[str, Any]:
        """
        获取视频信息

        参数:
            video_path: 视频文件路径

        返回:
            Dict: 视频信息
        """
        # Windows 中文路径兼容处理
        import platform
        if platform.system() == 'Windows':
            # Windows 上使用 numpy unicode 字符串
            video_path = str(video_path).encode('utf-8').decode('utf-8')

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

    def frame_to_image_bytes(self, frame: np.ndarray, quality: int = 85) -> bytes:
        """
        将帧转换为图片字节（原始分辨率）

        参数:
            frame: OpenCV 图像 (BGR)
            quality: JPEG质量(1-100), 默认85

        返回:
            bytes: JPEG 格式的图片字节数据
        """
        # 转换为 RGB
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

        # 转换为 PIL Image
        pil_image = Image.fromarray(frame_rgb)

        # 保存为 JPEG 字节（JPEG比PNG更小）
        img_byte_arr = io.BytesIO()
        pil_image.save(img_byte_arr, format='JPEG', quality=quality, optimize=True)
        img_byte_arr = img_byte_arr.getvalue()

        return img_byte_arr

    def _process_frame_batch(self, test_video_path: str, reference_video_path: str,
                          frame_indices: list, test_info: dict, group_idx: int,
                          target_width: int, target_height: int, scale_factor: float) -> list:
        """
        处理一批帧（在单个线程中运行，按批次读取）

        参数:
            test_video_path: 待评测视频路径
            reference_video_path: 参考视频路径
            frame_indices: 帧索引列表
            test_info: 视频信息
            group_idx: 组索引（用于日志）
            target_width: 目标宽度
            target_height: 目标高度
            scale_factor: 缩放因子

        返回:
            list: 处理结果列表
        """
        import threading
        import platform
        results = []

        thread_id = threading.get_ident()
        logger.info(f"[线程-{thread_id}] 批次 [{group_idx}] 开始处理 {len(frame_indices)} 帧")

        # Windows 中文路径兼容处理
        if platform.system() == 'Windows':
            test_video_path = str(test_video_path).encode('utf-8').decode('utf-8')
            reference_video_path = str(reference_video_path).encode('utf-8').decode('utf-8')

        # 每个线程独立的视频捕获器
        test_cap = cv2.VideoCapture(test_video_path)
        ref_cap = cv2.VideoCapture(reference_video_path)

        try:
            for frame_idx in frame_indices:
                # 定位到指定帧
                test_cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
                ref_cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)

                ret_test, frame_test = test_cap.read()
                ret_ref, frame_ref = ref_cap.read()

                if not ret_test or not ret_ref:
                    logger.warning(f"[线程-{thread_id}] 帧 {frame_idx} 读取失败")
                    continue

                # 转换为RGB
                frame_test_rgb = cv2.cvtColor(frame_test, cv2.COLOR_BGR2RGB)
                frame_ref_rgb = cv2.cvtColor(frame_ref, cv2.COLOR_BGR2RGB)

                # 缩放分辨率（如果需要）
                if scale_factor != 1.0:
                    frame_test_rgb = cv2.resize(
                        frame_test_rgb,
                        (target_width, target_height),
                        interpolation=cv2.INTER_AREA
                    )
                    frame_ref_rgb = cv2.resize(
                        frame_ref_rgb,
                        (target_width, target_height),
                        interpolation=cv2.INTER_AREA
                    )

                # 确保尺寸一致
                if frame_test_rgb.shape != frame_ref_rgb.shape:
                    frame_ref_rgb = cv2.resize(
                        frame_ref_rgb,
                        (frame_test_rgb.shape[1], frame_test_rgb.shape[0])
                    )

                # 转换为LAB空间
                lab_test = self.delta_e_calculator.rgb_to_lab(frame_test_rgb)
                lab_ref = self.delta_e_calculator.rgb_to_lab(frame_ref_rgb)

                # 计算时间戳
                timestamp = frame_idx / test_info['fps']

                # 生成图片（如果需要）
                test_image = None
                ref_image = None
                heatmap_image = None
                de_stats = None
                delta_e = 0.0

                if self.include_frames:
                    # 需要生成标注图时才计算完整ΔE矩阵
                    de_stats = self.delta_e_calculator.delta_e_2000(lab_test, lab_ref, mode='full', num_workers=1)
                    delta_e = de_stats['mean']

                    # 使用原始 BGR 帧生成图片
                    test_image = self.frame_to_image_bytes(frame_test, quality=85)
                    ref_image = self.frame_to_image_bytes(frame_ref, quality=85)

                    # 生成差异区域标注图
                    heatmap_image = self.create_heatmap(
                        de_stats['de_matrix'],
                        frame_test_rgb,
                        min_threshold=3.0,
                        max_intervals=5,
                        line_thickness=3
                    )
                else:
                    # 不需要生成标注图时，只计算统计信息（大幅提升性能）
                    de_stats = self.delta_e_calculator.delta_e_2000(lab_test, lab_ref, mode='detailed', num_workers=1)
                    delta_e = de_stats['mean']

                # 记录结果
                result = {
                    '时间(秒)': round(timestamp, 3),
                    '帧号': frame_idx + 1,
                    'ΔE*00值': round(delta_e, 4),
                    'ΔE*00最大值': round(de_stats['max'], 4),
                    'ΔE*00最小值': round(de_stats['min'], 4),
                    'ΔE*00中位数': round(de_stats['median'], 4)
                }

                if self.include_frames:
                    result['待评测帧'] = test_image
                    result['参考帧'] = ref_image
                    result['差异区域标注'] = heatmap_image

                results.append(result)

        finally:
            test_cap.release()
            ref_cap.release()

        logger.info(f"[线程-{thread_id}] 批次 [{group_idx}] 完成，处理了 {len(results)} 帧")

        return results

    def create_heatmap(self, de_matrix: np.ndarray, frame_rgb: np.ndarray,
                      min_threshold: float = 3.0, max_intervals: int = 5,
                      line_thickness: int = 3) -> bytes:
        """
        创建ΔE差异区域标注图（原始分辨率，仅文字标注，不绘制边界）

        参数:
            de_matrix: ΔE值矩阵，shape为(H, W)
            frame_rgb: 原始RGB图像，shape为(H, W, 3)
            min_threshold: 最小阈值，小于此值的像素归为一类区域（默认3.0）
            max_intervals: 最大区间数（默认5）
            line_thickness: 未使用（保留参数）

        返回:
            bytes: JPEG 格式的标注图像字节数据
        """
        import scipy.ndimage as ndimage

        h, w = de_matrix.shape

        # 创建标注图像的副本
        annotated_frame = frame_rgb.copy()

        # 确定得分区间
        max_de = np.max(de_matrix)

        # 区间划分策略
        intervals = []

        # 区间1: 小于等于min_threshold的像素
        intervals.append({
            'min': 0.0,
            'max': min_threshold,
            'label': f'<={min_threshold:.1f}'
        })

        # 区间2及以上: 大于min_threshold的像素，按最大值划分区间
        if max_de > min_threshold:
            remaining_intervals = max_intervals - 1
            if remaining_intervals > 0:
                interval_size = (max_de - min_threshold) / remaining_intervals
                for i in range(remaining_intervals):
                    interval_min = min_threshold + i * interval_size
                    interval_max = min_threshold + (i + 1) * interval_size
                    if i == remaining_intervals - 1:
                        interval_max = max_de  # 最后一个区间包含最大值

                    intervals.append({
                        'min': interval_min,
                        'max': interval_max,
                        'label': f'{interval_min:.1f}-{interval_max:.1f}'
                    })

        # 存储所有标注位置（位置和边界矩形）
        labeled_regions = []  # 每个元素: (center_x, center_y, text_width, text_height)

        # 只对得分>min_threshold的区域标注
        for interval in intervals:
            if interval['min'] == 0:
                continue  # 跳过低分区域，只标注高差异区域

            mask = (de_matrix > interval['min']) & (de_matrix <= interval['max'])
            mask = mask.astype(np.uint8)

            # 如果有像素在这个区间
            if np.any(mask):
                # 使用连通区域分析，将相邻的同区间像素合并
                labeled, num_features = ndimage.label(mask)

                # 对每个连通区域标注文字和轮廓
                for i in range(1, num_features + 1):
                    region_mask = (labeled == i).astype(np.uint8)

                    # 计算该区域的平均ΔE值
                    region_de_values = de_matrix[region_mask > 0]
                    region_avg_de = np.mean(region_de_values)

                    # 只标注大区域（避免过多小区域文字）
                    region_pixels = np.sum(region_mask)
                    min_region_size = min(h, w) // 50  # 最小区域尺寸

                    if region_pixels >= min_region_size and num_features <= 20:
                        # 计算区域质心
                        moments = cv2.moments(region_mask)
                        if moments['m00'] > 0:
                            center_x = int(moments['m10'] / moments['m00'])
                            center_y = int(moments['m01'] / moments['m00'])

                            # 提取区域轮廓并绘制（像等高线）
                            contours, _ = cv2.findContours(region_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                            contour_color = (0, 255, 255)  # 黄色轮廓
                            contour_thickness = max(2, int(min(h, w) / 500))
                            cv2.drawContours(annotated_frame, contours, -1, contour_color, contour_thickness)

                            # 标注得分值
                            score_text = f"{region_avg_de:.1f}"

                            # 根据图像尺寸调整字体大小（与图例一致）
                            font_scale = max(0.8, min(h, w) / 1400.0)
                            line_thickness_text = max(2, int(font_scale * 2))
                            font = cv2.FONT_HERSHEY_SIMPLEX

                            # 计算文字尺寸
                            (text_width, text_height), baseline = cv2.getTextSize(score_text, font, font_scale, line_thickness_text)
                            bg_margin = 8

                            # 初始边界
                            bg_x1 = center_x - text_width//2 - bg_margin
                            bg_y1 = center_y - text_height//2 - bg_margin
                            bg_x2 = center_x + text_width//2 + bg_margin
                            bg_y2 = center_y + text_height//2 + bg_margin

                            # 检查是否与已有标注区域重叠
                            max_shrink_ratio = 0.5  # 最大缩小比例50%
                            has_overlap = False

                            for px, py, ptw, pth in labeled_regions:
                                # 计算已有区域的边界
                                pb_x1 = px - ptw//2 - bg_margin
                                pb_y1 = py - pth//2 - bg_margin
                                pb_x2 = px + ptw//2 + bg_margin
                                pb_y2 = py + pth//2 + bg_margin

                                # 检查是否重叠
                                if not (bg_x2 <= pb_x1 or bg_x1 >= pb_x2 or bg_y2 <= pb_y1 or bg_y1 >= pb_y2):
                                    # 有重叠，尝试缩小边界
                                    has_overlap = True

                                    # 计算重叠量
                                    overlap_x = max(0, min(bg_x2, pb_x2) - max(bg_x1, pb_x1))
                                    overlap_y = max(0, min(bg_y2, pb_y2) - max(bg_y1, pb_y1))

                                    # 按重叠方向缩小边界
                                    if overlap_x > 0:
                                        # 水平方向重叠，缩小宽度
                                        shrink_x = min(overlap_x / 2 + 5, text_width * max_shrink_ratio)
                                        if bg_x1 > pb_x1:  # 在右侧
                                            bg_x1 += shrink_x
                                        else:  # 在左侧
                                            bg_x2 -= shrink_x

                                    if overlap_y > 0:
                                        # 垂直方向重叠，缩小高度
                                        shrink_y = min(overlap_y / 2 + 5, text_height * max_shrink_ratio)
                                        if bg_y1 > pb_y1:  # 在下方
                                            bg_y1 += shrink_y
                                        else:  # 在上方
                                            bg_y2 -= shrink_y

                            # 确保不超出图像边界
                            bg_x1 = max(0, bg_x1)
                            bg_y1 = max(0, bg_y1)
                            bg_x2 = min(w, bg_x2)
                            bg_y2 = min(h, bg_y2)

                            # 确保最小尺寸
                            if bg_x2 - bg_x1 < text_width or bg_y2 - bg_y1 < text_height:
                                # 如果缩小后太小，跳过此标注
                                continue

                            # 如果有重叠，检查调整后是否仍然重叠
                            if has_overlap:
                                current_text_width = bg_x2 - bg_x1 - 2 * bg_margin
                                current_text_height = bg_y2 - bg_y1 - 2 * bg_margin
                                still_overlapping = False
                                for px, py, ptw, pth in labeled_regions:
                                    pb_x1 = px - ptw//2 - bg_margin
                                    pb_y1 = py - pth//2 - bg_margin
                                    pb_x2 = px + ptw//2 + bg_margin
                                    pb_y2 = py + pth//2 + bg_margin
                                    if not (bg_x2 <= pb_x1 or bg_x1 >= pb_x2 or bg_y2 <= pb_y1 or bg_y1 >= pb_y2):
                                        # 仍然重叠，跳过
                                        still_overlapping = True
                                        break

                                if still_overlapping:
                                    continue

                            # 记录已标注的区域（使用质心和原始文字尺寸）
                            labeled_regions.append((center_x, center_y, text_width, text_height))

                            # 使用PIL绘制半透明背景和文字
                            from PIL import Image as PILImage, ImageDraw, ImageFont

                            # 转换为PIL图像用于绘制半透明
                            pil_img = PILImage.fromarray(annotated_frame)
                            draw = ImageDraw.Draw(pil_img, 'RGBA')

                            # 绘制半透明背景
                            draw.rectangle([bg_x1, bg_y1, bg_x2, bg_y2],
                                        fill=(0, 0, 0, 180))  # 半透明黑色

                            # 计算文字绘制位置（居中）
                            text_draw_x = bg_x1 + bg_margin
                            text_draw_y = bg_y1 + bg_margin - 2  # 微调位置

                            # 计算PIL字体大小（基于OpenCV字体比例）
                            # OpenCV的font_scale约等于PIL字体大小的1/30
                            pil_font_size = int(font_scale * 30)
                            pil_font_size = max(pil_font_size, 20)  # 最小20号字体

                            # 尝试加载系统字体，失败则使用默认字体
                            try:
                                # 尝试使用系统支持的字体（无衬线字体更清晰）
                                pil_font = ImageFont.truetype("DejaVuSans.ttf", pil_font_size)
                            except:
                                try:
                                    pil_font = ImageFont.truetype("arial.ttf", pil_font_size)
                                except:
                                    try:
                                        pil_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", pil_font_size)
                                    except:
                                        # 都失败则使用默认字体（虽然无法指定大小，但至少能显示）
                                        pil_font = None

                            # 绘制文字
                            draw.text((text_draw_x, text_draw_y),
                                     score_text,
                                     fill=(255, 255, 255, 255),  # 白色
                                     font=pil_font)

                            # 转换回numpy数组
                            annotated_frame = np.array(pil_img)

        # 在图像左上角添加图例
        legend_y = int(60 * min(h, w) / 1000.0)
        legend_x = int(30 * min(h, w) / 1000.0)
        font_scale = max(0.8, min(h, w) / 1400.0)
        font = cv2.FONT_HERSHEY_SIMPLEX

        # 绘制图例背景
        max_legend_height = len(intervals) * int(40 * font_scale) + 25
        cv2.rectangle(annotated_frame,
                     (legend_x - 15, legend_y - 35),
                     (legend_x + 220, legend_y + max_legend_height),
                     (0, 0, 0), -1)  # 纯黑色背景

        for i, interval in enumerate(intervals):
            text = interval['label']

            # 绘制文字（使用数字+空格代替圆点，避免乱码）
            cv2.putText(annotated_frame, f"{i+1}. {text}",
                       (legend_x, legend_y),
                       font, font_scale, (255, 255, 255), max(2, int(font_scale * 2)))

            legend_y += int(35 * font_scale) + 5

        # 转换为字节（JPEG格式，质量90）
        pil_image = Image.fromarray(annotated_frame)
        img_byte_arr = io.BytesIO()
        pil_image.save(img_byte_arr, format='JPEG', quality=90, optimize=True)
        img_byte_arr = img_byte_arr.getvalue()

        return img_byte_arr
    
    def evaluate_videos(self, test_video_path: str, reference_video_path: str,
                        progress_callback=None) -> str:
        """
        评估两个视频的颜色差异

        参数:
            test_video_path: 待评测视频路径
            reference_video_path: 标准参考视频路径
            progress_callback: 进度回调函数，格式为 callback(current, total)

        返回:
            str: 输出Excel文件路径
        """
        logger.info(f"开始评估视频:")
        logger.info(f"  待评测视频: {test_video_path}")
        logger.info(f"  参考视频: {reference_video_path}")
        logger.info(f"  优化设置: 采样间隔={self.frame_interval}, "
                   f"分辨率缩放={self.scale_factor:.2f}, 线程数={self.num_threads}")

        # 获取视频信息前，通知进入准备状态
        if progress_callback:
            progress_callback(-1, 0)  # -1 表示"准备中"状态
            logger.info("进入准备状态...")

        # 获取视频信息
        test_info = self.get_video_info(test_video_path)
        ref_info = self.get_video_info(reference_video_path)

        logger.info(f"待评测视频信息: 帧数={test_info['frame_count']}, "
                   f"FPS={test_info['fps']:.2f}, 时长={test_info['duration']:.2f}s, "
                   f"分辨率={test_info['width']}x{test_info['height']}")
        logger.info(f"参考视频信息: 帧数={ref_info['frame_count']}, "
                   f"FPS={ref_info['fps']:.2f}, 时长={ref_info['duration']:.2f}s, "
                   f"分辨率={ref_info['width']}x{ref_info['height']}")

        # 检查两个视频的分辨率是否一致
        if test_info['width'] != ref_info['width'] or test_info['height'] != ref_info['height']:
            error_msg = f"两个视频的分辨率不一致！待评测视频: {test_info['width']}x{test_info['height']}, 参考视频: {ref_info['width']}x{ref_info['height']}"
            logger.error(error_msg)
            raise ValueError(error_msg)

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

        # 生成需要处理的帧索引列表
        frame_indices = list(range(0, min_frame_count, self.frame_interval))
        logger.info(f"待处理帧索引总数: {len(frame_indices)}")

        # 第二步：将帧索引分配到多个线程组（使用用户配置的批次大小）
        batch_size = self.batch_size  # 每批处理的帧数（用户可配置，默认5帧）
        num_workers = self.num_threads

        # 如果帧数少于线程数，只创建与帧数相等的工作组
        num_workers = min(num_workers, len(frame_indices))
        # 避免num_workers为0
        if num_workers == 0:
            num_workers = 1

        # 将帧索引按批次分配
        frame_batches = []
        for i in range(0, len(frame_indices), batch_size):
            batch = frame_indices[i:i+batch_size]
            frame_batches.append(batch)

        # 将批次分配到工作组
        batch_groups = [[] for _ in range(num_workers)]
        for i, batch in enumerate(frame_batches):
            group_idx = i % num_workers
            batch_groups[group_idx].append(batch)

        logger.info(f"多线程配置: 用户设置线程数={self.num_threads}, 实际使用线程数={num_workers}")
        logger.info(f"批次配置: 总批次={len(frame_batches)}, 每批最多={batch_size}帧")
        logger.info(f"批次分配: {len(batch_groups)} 个工作组")
        for idx, batches in enumerate(batch_groups):
            total_frames = sum(len(b) for b in batches)
            logger.info(f"  工作组 {idx + 1}: {len(batches)} 个批次, 共 {total_frames} 帧")

        # 第三步：多线程并行处理（分批处理）
        import threading
        from concurrent.futures import ThreadPoolExecutor, as_completed
        all_results = []
        completed_count = 0
        total_batches = sum(len(batches) for batches in batch_groups)

        logger.info(f"启动多线程处理，当前主线程ID: {threading.get_ident()}")

        # 立即显示初始进度（0%），让用户看到进度条
        if progress_callback:
            progress_callback(0, len(frame_indices))
            logger.info("已显示初始进度条（0/0）")

        with ThreadPoolExecutor(max_workers=num_workers) as executor:
            # 提交所有批次任务
            future_to_group = {}
            submitted_count = 0
            for group_idx, batches in enumerate(batch_groups):
                if len(batches) > 0:
                    logger.info(f"开始向工作组 {group_idx + 1} 提交 {len(batches)} 个批次")
                    for batch_idx, batch in enumerate(batches):
                        logger.info(f"  准备提交批次 [{group_idx}-{batch_idx}]，包含 {len(batch)} 帧")
                        future = executor.submit(
                            self._process_frame_batch,
                            test_video_path,
                            reference_video_path,
                            batch,
                            test_info,
                            f"{group_idx}-{batch_idx}",
                            target_width,
                            target_height,
                            self.scale_factor
                        )
                        future_to_group[future] = f"{group_idx}-{batch_idx}"
                        submitted_count += 1
                        logger.info(f"  批次 [{group_idx}-{batch_idx}] 已提交（总计: {submitted_count}/{total_batches}）")

            logger.info(f"已提交 {len(future_to_group)} 个批次任务到线程池")
            logger.info(f"等待批次任务执行完成...")

            # 等待任务完成并收集结果
            for future in as_completed(future_to_group):
                group_batch_id = future_to_group[future]
                try:
                    batch_results = future.result()
                    all_results.extend(batch_results)
                    completed_count += 1

                    # 更新进度（实时更新）
                    if progress_callback:
                        progress_callback(len(all_results), len(frame_indices))
                        logger.info(f"进度更新: {len(all_results)}/{len(frame_indices)} 帧")

                    logger.info(f"批次 [{group_batch_id}] 完成，处理了 {len(batch_results)} 帧")

                except Exception as e:
                    logger.error(f"批次 [{group_batch_id}] 处理失败: {e}")
                    import traceback
                    traceback.print_exc()

        logger.info(f"所有帧处理完成，共处理 {len(all_results)} 帧")

        # 转换为DataFrame
        df = pd.DataFrame(all_results)

        # 计算统计信息
        stats = {
            '总帧数': len(all_results),
            '平均ΔE*00值': df['ΔE*00值'].mean(),
            '最大ΔE*00值': df['ΔE*00值'].max(),
            '最小ΔE*00值': df['ΔE*00值'].min(),
            '中位数ΔE*00值': df['ΔE*00值'].median(),
            '标准差': df['ΔE*00值'].std()
        }

        logger.info("评估统计:")
        for key, value in stats.items():
            logger.info(f"  {key}: {value:.4f}")

        # 检查是否达到输出阈值
        avg_delta_e = stats['平均ΔE*00值']
        if avg_delta_e < self.output_threshold:
            logger.info(f"平均ΔE*00值 ({avg_delta_e:.4f}) 低于输出阈值 ({self.output_threshold})，不输出文件")
            return None

        # 生成输出文件名基础
        timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")
        test_name = Path(test_video_path).stem
        ref_name = Path(reference_video_path).stem
        output_prefix = f"DeltaE00_Evaluation_{test_name}_vs_{ref_name}_{timestamp_str}"

        # 分批写入Excel文件
        output_files = []
        current_results = []
        current_size_estimate = 0

        # 估算图片大小：假设每张图片平均为0.5MB (基于原始分辨率JPEG压缩)
        avg_image_size_mb = 0.5
        headers_size_mb = 0.1  # Excel头部和元数据大小估计

        for idx, result in enumerate(all_results):
            # 估算当前帧数据大小
            frame_size_mb = headers_size_mb
            if self.include_frames:
                frame_size_mb += len(result.get('待评测帧', b'')) / (1024 * 1024)
                frame_size_mb += len(result.get('参考帧', b'')) / (1024 * 1024)
                frame_size_mb += len(result.get('差异区域标注', b'')) / (1024 * 1024)

            # 检查是否需要分文件
            if current_size_estimate + frame_size_mb > self.max_excel_size_mb and len(current_results) > 0:
                # 保存当前批次
                output_file = self._write_excel_batch(
                    output_prefix,
                    len(output_files) + 1,
                    current_results,
                    stats,
                    test_info,
                    ref_info,
                    test_video_path,
                    reference_video_path
                )
                if output_file:
                    output_files.append(output_file)

                # 重置
                current_results = []
                current_size_estimate = 0

            # 添加到当前批次
            current_results.append(result)
            current_size_estimate += frame_size_mb

        # 保存最后一批
        if len(current_results) > 0:
            output_file = self._write_excel_batch(
                output_prefix,
                len(output_files) + 1,
                current_results,
                stats,
                test_info,
                ref_info,
                test_video_path,
                reference_video_path
            )
            if output_file:
                output_files.append(output_file)

        logger.info(f"评估完成，共生成 {len(output_files)} 个Excel文件")
        return output_files[0] if len(output_files) == 1 else output_files

    def _write_excel_batch(self, output_prefix: str, batch_num: int,
                          results: list, stats: dict,
                          test_info: dict, ref_info: dict,
                          test_video_path: str, reference_video_path: str) -> str:
        """
        写入一批结果到Excel文件

        参数:
            output_prefix: 输出文件名前缀
            batch_num: 批次号
            results: 结果数据
            stats: 统计信息
            test_info: 待评测视频信息
            ref_info: 参考视频信息
            test_video_path: 待评测视频路径
            reference_video_path: 参考视频路径

        返回:
            str: 输出文件路径
        """
        from openpyxl import Workbook
        from openpyxl.drawing.image import Image as XLImage

        # 生成输出文件名
        batch_str = f"_part{batch_num}" if batch_num > 1 else ""
        output_file = self.output_dir / f"{output_prefix}{batch_str}.xlsx"

        wb = Workbook()
        ws = wb.active
        ws.title = "帧级评估结果"

        # 写入表头
        headers = list(results[0].keys())
        for col_idx, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col_idx, value=header)
            cell.font = openpyxl.styles.Font(bold=True)

        # 写入数据
        for row_idx, row_data in enumerate(results, 2):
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
        ws.column_dimensions['C'].width = 15  # ΔE*00值
        ws.column_dimensions['D'].width = 15  # ΔE*00最大值
        ws.column_dimensions['E'].width = 15  # ΔE*00最小值
        ws.column_dimensions['F'].width = 15  # ΔE*00中位数

        if self.include_frames:
            # 设置图片列的列宽
            ws.column_dimensions['G'].width = 40  # 待评测帧（更宽以适应原始分辨率）
            ws.column_dimensions['H'].width = 40  # 参考帧
            ws.column_dimensions['I'].width = 40  # 差异区域标注

            # 插入图片（原始分辨率）
            for row_idx, row_data in enumerate(results, 2):
                # 待评测帧 (列G)
                if '待评测帧' in row_data and row_data['待评测帧']:
                    img = XLImage(io.BytesIO(row_data['待评测帧']))
                    # 保持原始比例，限制最大宽度为400像素
                    img.width = min(400, img.width)
                    img.height = min(300, int(img.height * (min(400, img.width) / img.width)))
                    img.anchor = f'G{row_idx}'
                    ws.add_image(img)
                    ws.row_dimensions[row_idx].height = 80

                # 参考帧 (列H)
                if '参考帧' in row_data and row_data['参考帧']:
                    img = XLImage(io.BytesIO(row_data['参考帧']))
                    img.width = min(400, img.width)
                    img.height = min(300, int(img.height * (min(400, img.width) / img.width)))
                    img.anchor = f'H{row_idx}'
                    ws.add_image(img)
                    if ws.row_dimensions[row_idx].height < 80:
                        ws.row_dimensions[row_idx].height = 80

                # 差异区域标注 (列I)
                if '差异区域标注' in row_data and row_data['差异区域标注']:
                    img = XLImage(io.BytesIO(row_data['差异区域标注']))
                    img.width = min(400, img.width)
                    img.height = min(300, int(img.height * (min(400, img.width) / img.width)))
                    img.anchor = f'I{row_idx}'
                    ws.add_image(img)
                    if ws.row_dimensions[row_idx].height < 80:
                        ws.row_dimensions[row_idx].height = 80

        # 写入统计信息工作表
        ws_stats = wb.create_sheet("统计信息")
        for row_idx, (key, value) in enumerate(stats.items(), 1):
            ws_stats.cell(row=row_idx, column=1, value=key)
            # 确保值可以被Excel正确写入
            if isinstance(value, (int, np.integer)):
                ws_stats.cell(row=row_idx, column=2, value=int(value))
            elif isinstance(value, (float, np.floating)):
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
