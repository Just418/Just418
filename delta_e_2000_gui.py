#!/usr/bin/env python3
"""
ΔE*00 (CIE 2000) 颜色差异评估工具 - GUI界面
Delta E 2000 Color Difference Evaluation Tool - GUI Interface

支持Windows和Ubuntu平台，提供图形化界面选择视频文件并评估颜色差异。
"""

import sys
import os
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import threading
from pathlib import Path
from datetime import datetime
import logging

# 导入核心评估器
from delta_e_2000_evaluator import VideoEvaluator

# 配置日志 - 同时输出到文件、控制台和GUI
# 在Windows上双击exe启动时，会自动附加控制台窗口
log_dir = Path(__file__).parent.parent / "logs"
log_dir.mkdir(parents=True, exist_ok=True)
log_file = log_dir / f"delta_e_gui_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

# 创建formatter
formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')

# 1. 文件handler
file_handler = logging.FileHandler(log_file, encoding='utf-8')
file_handler.setLevel(logging.INFO)
file_handler.setFormatter(formatter)
logger.addHandler(file_handler)

# 2. 控制台handler（输出到Windows CMD窗口）
console_handler = logging.StreamHandler(sys.stdout)
console_handler.setLevel(logging.INFO)
console_handler.setFormatter(formatter)
logger.addHandler(console_handler)

logger.info(f"GUI日志文件: {log_file}")
logger.info(f"日志已同时输出到: 文件({log_file}) + 控制台 + GUI文本框")


class DeltaEGUI:
    """ΔE*00 评估工具GUI"""
    
    def __init__(self, output_dir: str = "./evaluation_results"):
        """
        初始化GUI
        
        参数:
            output_dir: 默认输出目录
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        self.test_video_path = None
        self.reference_video_path = None
        self.evaluator = None
        self.is_evaluating = False
        
        self.root = tk.Tk()
        self.root.title("ΔE*00 (CIE 2000) 颜色差异评估工具")
        self.root.geometry("800x900")
        
        # 设置图标（如果存在）
        try:
            if sys.platform == "win32":
                self.root.iconbitmap('icon.ico')
        except:
            pass
        
        self._create_widgets()
        
        logger.info("GUI界面初始化完成")
    
    def _create_widgets(self):
        """创建GUI组件"""
        # 主框架
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # 配置网格权重
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(0, weight=1)
        
        # 标题
        title_label = ttk.Label(
            main_frame,
            text="ΔE*00 (CIE 2000) 颜色差异评估工具",
            font=('Arial', 16, 'bold')
        )
        title_label.grid(row=0, column=0, pady=(0, 20))
        
        # ============ 文件选择区域 ============
        files_frame = ttk.LabelFrame(main_frame, text="视频文件选择", padding="10")
        files_frame.grid(row=1, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        files_frame.columnconfigure(1, weight=1)

        # 待评测视频
        ttk.Label(files_frame, text="待评测视频:").grid(row=0, column=0, sticky=tk.W, pady=5)
        self.test_video_entry = ttk.Entry(files_frame, width=60)
        self.test_video_entry.grid(row=0, column=1, padx=5, pady=5, sticky=(tk.W, tk.E))
        ttk.Button(files_frame, text="浏览...",
                  command=self._select_test_video).grid(row=0, column=2, padx=5, pady=5)
        self.test_info_label = ttk.Label(files_frame, text="帧数: 0", font=('Arial', 9), foreground='gray')
        self.test_info_label.grid(row=0, column=1, sticky=tk.E, padx=(5, 0))

        # 参考视频
        ttk.Label(files_frame, text="参考视频:").grid(row=1, column=0, sticky=tk.W, pady=5)
        self.ref_video_entry = ttk.Entry(files_frame, width=60)
        self.ref_video_entry.grid(row=1, column=1, padx=5, pady=5, sticky=(tk.W, tk.E))
        ttk.Button(files_frame, text="浏览...",
                  command=self._select_reference_video).grid(row=1, column=2, padx=5, pady=5)
        self.ref_info_label = ttk.Label(files_frame, text="帧数: 0", font=('Arial', 9), foreground='gray')
        self.ref_info_label.grid(row=1, column=1, sticky=tk.E, padx=(5, 0))
        
        # ============ 选项区域 ============
        options_frame = ttk.LabelFrame(main_frame, text="评估选项", padding="10")
        options_frame.grid(row=2, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        options_frame.columnconfigure(1, weight=1)

        # 输出目录
        ttk.Label(options_frame, text="输出目录:").grid(row=0, column=0, sticky=tk.W, pady=5)
        self.output_entry = ttk.Entry(options_frame, width=60)
        self.output_entry.insert(0, str(self.output_dir))
        self.output_entry.grid(row=0, column=1, padx=5, pady=5, sticky=(tk.W, tk.E))
        ttk.Button(options_frame, text="浏览...",
                  command=self._select_output_dir).grid(row=0, column=2, padx=5, pady=5)

        # 输出阈值
        ttk.Label(options_frame, text="输出阈值:").grid(row=1, column=0, sticky=tk.W, pady=5)
        self.output_threshold_entry = ttk.Entry(options_frame, width=20)
        self.output_threshold_entry.insert(0, "0.0")
        self.output_threshold_entry.grid(row=1, column=1, padx=5, pady=5, sticky=tk.W)
        ttk.Label(options_frame,
                 text="平均ΔE*00值大于此值时才输出文件 (建议: 0.0=全部输出, 3.0=输出有问题视频, 5.0=仅输出严重问题)",
                 font=('Arial', 8),
                 foreground='gray').grid(row=2, column=0, columnspan=3, sticky=tk.W, padx=5)

        # 缩略图选项
        self.include_frames_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(options_frame, text="在Excel中包含帧缩略图",
                     variable=self.include_frames_var).grid(row=3, column=0, sticky=tk.W, pady=5)

        # ============ 性能优化设置 ============
        performance_frame = ttk.LabelFrame(main_frame, text="性能优化（速度 vs 精度）", padding="10")
        performance_frame.grid(row=3, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        performance_frame.columnconfigure(1, weight=1)

        # 帧采样间隔
        ttk.Label(performance_frame, text="帧采样间隔:").grid(row=0, column=0, sticky=tk.W, pady=5)
        self.frame_interval_var = tk.StringVar(value="1")
        frame_interval_frame = ttk.Frame(performance_frame)
        frame_interval_frame.grid(row=0, column=1, sticky=tk.W, padx=5, pady=5)
        ttk.Radiobutton(frame_interval_frame, text="1帧 (最精确)", variable=self.frame_interval_var,
                       value="1").pack(side=tk.LEFT, padx=5)
        ttk.Radiobutton(frame_interval_frame, text="2帧 (较快)", variable=self.frame_interval_var,
                       value="2").pack(side=tk.LEFT, padx=5)
        ttk.Radiobutton(frame_interval_frame, text="5帧 (很快)", variable=self.frame_interval_var,
                       value="5").pack(side=tk.LEFT, padx=5)
        ttk.Radiobutton(frame_interval_frame, text="10帧 (极速)", variable=self.frame_interval_var,
                       value="10").pack(side=tk.LEFT, padx=5)

        # 分辨率缩放
        ttk.Label(performance_frame, text="分辨率缩放:").grid(row=1, column=0, sticky=tk.W, pady=5)
        self.scale_factor_var = tk.StringVar(value="1.0")
        scale_factor_frame = ttk.Frame(performance_frame)
        scale_factor_frame.grid(row=1, column=1, sticky=tk.W, padx=5, pady=5)
        ttk.Radiobutton(scale_factor_frame, text="原始 (1.0)", variable=self.scale_factor_var,
                       value="1.0").pack(side=tk.LEFT, padx=5)
        ttk.Radiobutton(scale_factor_frame, text="1/2 (0.5)", variable=self.scale_factor_var,
                       value="0.5").pack(side=tk.LEFT, padx=5)
        ttk.Radiobutton(scale_factor_frame, text="1/4 (0.25)", variable=self.scale_factor_var,
                       value="0.25").pack(side=tk.LEFT, padx=5)
        ttk.Radiobutton(scale_factor_frame, text="1/8 (0.125)", variable=self.scale_factor_var,
                       value="0.125").pack(side=tk.LEFT, padx=5)

        # 线程数
        ttk.Label(performance_frame, text="线程数:").grid(row=2, column=0, sticky=tk.W, pady=5)
        self.num_threads_var = tk.StringVar(value="1")
        num_threads_frame = ttk.Frame(performance_frame)
        num_threads_frame.grid(row=2, column=1, sticky=tk.W, padx=5, pady=5)
        ttk.Radiobutton(num_threads_frame, text="1 (单线程)", variable=self.num_threads_var,
                       value="1").pack(side=tk.LEFT, padx=5)
        ttk.Radiobutton(num_threads_frame, text="2", variable=self.num_threads_var,
                       value="2").pack(side=tk.LEFT, padx=5)
        ttk.Radiobutton(num_threads_frame, text="4", variable=self.num_threads_var,
                       value="4").pack(side=tk.LEFT, padx=5)
        ttk.Radiobutton(num_threads_frame, text="8", variable=self.num_threads_var,
                       value="8").pack(side=tk.LEFT, padx=5)

        # 批次大小
        ttk.Label(performance_frame, text="每批帧数:").grid(row=3, column=0, sticky=tk.W, pady=5)
        self.batch_size_var = tk.StringVar(value="5")
        batch_size_frame = ttk.Frame(performance_frame)
        batch_size_frame.grid(row=3, column=1, sticky=tk.W, padx=5, pady=5)
        ttk.Radiobutton(batch_size_frame, text="1帧", variable=self.batch_size_var,
                       value="1").pack(side=tk.LEFT, padx=5)
        ttk.Radiobutton(batch_size_frame, text="3帧", variable=self.batch_size_var,
                       value="3").pack(side=tk.LEFT, padx=5)
        ttk.Radiobutton(batch_size_frame, text="5帧 (推荐)", variable=self.batch_size_var,
                       value="5").pack(side=tk.LEFT, padx=5)
        ttk.Radiobutton(batch_size_frame, text="10帧", variable=self.batch_size_var,
                       value="10").pack(side=tk.LEFT, padx=5)

        # GPU加速
        self.use_gpu_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(performance_frame, text="启用GPU加速（需要安装PyTorch和CUDA）",
                     variable=self.use_gpu_var).grid(row=4, column=0, columnspan=2, sticky=tk.W, pady=5)

        # 优化提示
        tip_label = ttk.Label(
            performance_frame,
            text="提示: 更大的采样间隔和更小的分辨率可显著提升速度，但会降低精度。\n每批帧数越小，进度条响应越快。\nGPU加速可大幅提升包含帧缩略图时的计算速度。",
            font=('Arial', 9),
            foreground='gray'
        )
        tip_label.grid(row=5, column=0, columnspan=2, pady=(10, 0))
        
        # ============ 控制按钮区域 ============
        control_frame = ttk.Frame(main_frame)
        control_frame.grid(row=4, column=0, pady=(0, 10))
        
        self.evaluate_btn = ttk.Button(
            control_frame,
            text="开始评估",
            command=self._start_evaluation,
            state=tk.NORMAL
        )
        self.evaluate_btn.pack(side=tk.LEFT, padx=5)
        
        self.clear_btn = ttk.Button(
            control_frame,
            text="清空",
            command=self._clear_all
        )
        self.clear_btn.pack(side=tk.LEFT, padx=5)
        
        self.exit_btn = ttk.Button(
            control_frame,
            text="退出",
            command=self._exit_app
        )
        self.exit_btn.pack(side=tk.LEFT, padx=5)
        
        # ============ 进度条 ============
        self.progress = ttk.Progressbar(
            main_frame,
            orient=tk.HORIZONTAL,
            length=100,
            mode='determinate'
        )
        self.progress.grid(row=5, column=0, sticky=(tk.W, tk.E), pady=(5, 5))

        # ============ 文字进度显示 ============
        self.progress_label = ttk.Label(
            main_frame,
            text="进度: 0/0 帧",
            font=('Arial', 10)
        )
        self.progress_label.grid(row=6, column=0, pady=(0, 10))

        # ============ 日志输出区域 ============
        log_frame = ttk.LabelFrame(main_frame, text="评估日志", padding="10")
        log_frame.grid(row=7, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)
        main_frame.rowconfigure(7, weight=1)
        
        self.log_text = scrolledtext.ScrolledText(
            log_frame,
            height=25,
            width=80,
            wrap=tk.WORD
        )
        self.log_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # 配置日志文本颜色标签
        self.log_text.tag_config('INFO', foreground='black')
        self.log_text.tag_config('WARNING', foreground='orange')
        self.log_text.tag_config('ERROR', foreground='red')
        self.log_text.tag_config('SUCCESS', foreground='green')
        
        # 滚动条
        scrollbar = ttk.Scrollbar(log_frame, orient=tk.VERTICAL, command=self.log_text.yview)
        scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
        self.log_text['yscrollcommand'] = scrollbar.set
    
    def _select_test_video(self):
        """选择待评测视频"""
        filename = filedialog.askopenfilename(
            title="选择待评测视频",
            filetypes=[
                ("视频文件", "*.mp4 *.avi *.mov *.mkv *.ts *.m2ts"),
                ("所有文件", "*.*")
            ]
        )

        if filename:
            self.test_video_path = filename
            self.test_video_entry.delete(0, tk.END)
            self.test_video_entry.insert(0, filename)
            self._log(f"已选择待评测视频: {Path(filename).name}", 'INFO')
            # 获取并显示视频帧数
            self._update_video_info(filename, 'test')

    def _select_reference_video(self):
        """选择参考视频"""
        filename = filedialog.askopenfilename(
            title="选择参考视频",
            filetypes=[
                ("视频文件", "*.mp4 *.avi *.mov *.mkv *.ts *.m2ts"),
                ("所有文件", "*.*")
            ]
        )

        if filename:
            self.reference_video_path = filename
            self.ref_video_entry.delete(0, tk.END)
            self.ref_video_entry.insert(0, filename)
            self._log(f"已选择参考视频: {Path(filename).name}", 'INFO')
            # 获取并显示视频帧数
            self._update_video_info(filename, 'ref')

    def _update_video_info(self, video_path: str, video_type: str):
        """获取并显示视频信息"""
        try:
            import cv2
            cap = cv2.VideoCapture(video_path)
            if cap.isOpened():
                frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                fps = cap.get(cv2.CAP_PROP_FPS)
                width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                duration = frame_count / fps if fps > 0 else 0

                info_text = f"帧数: {frame_count} | {width}x{height} | {duration:.1f}s | {fps:.1f}fps"

                if video_type == 'test':
                    self.test_info_label.config(text=info_text)
                else:
                    self.ref_info_label.config(text=info_text)

                cap.release()
            else:
                if video_type == 'test':
                    self.test_info_label.config(text="无法读取视频信息")
                else:
                    self.ref_info_label.config(text="无法读取视频信息")
        except Exception as e:
            if video_type == 'test':
                self.test_info_label.config(text="读取失败")
            else:
                self.ref_info_label.config(text="读取失败")
    
    def _select_output_dir(self):
        """选择输出目录"""
        dirname = filedialog.askdirectory(title="选择输出目录")
        
        if dirname:
            self.output_dir = Path(dirname)
            self.output_entry.delete(0, tk.END)
            self.output_entry.insert(0, dirname)
            self._log(f"已设置输出目录: {dirname}", 'INFO')
    
    def _start_evaluation(self):
        """开始评估"""
        # 验证输入
        if not self.test_video_path or not self.reference_video_path:
            messagebox.showerror("错误", "请先选择待评测视频和参考视频！")
            return
        
        if not Path(self.test_video_path).exists():
            messagebox.showerror("错误", f"待评测视频文件不存在:\n{self.test_video_path}")
            return
        
        if not Path(self.reference_video_path).exists():
            messagebox.showerror("错误", f"参考视频文件不存在:\n{self.reference_video_path}")
            return
        
        # 禁用按钮
        self.evaluate_btn.config(state=tk.DISABLED)
        self.clear_btn.config(state=tk.DISABLED)
        self.is_evaluating = True
        
        # 启动评估线程
        thread = threading.Thread(target=self._run_evaluation)
        thread.daemon = True
        thread.start()
    
    def _run_evaluation(self):
        """运行评估（在后台线程中）"""
        try:
            self._log("="*60, 'INFO')
            self._log("开始评估...", 'INFO')
            self._log(f"待评测视频: {self.test_video_path}", 'INFO')
            self._log(f"参考视频: {self.reference_video_path}", 'INFO')
            self._log(f"输出目录: {self.output_dir}", 'INFO')
            self._log("="*60, 'INFO')

            # 获取视频信息
            import cv2
            test_cap = cv2.VideoCapture(self.test_video_path)
            ref_cap = cv2.VideoCapture(self.reference_video_path)

            test_info = {
                'fps': test_cap.get(cv2.CAP_PROP_FPS),
                'frame_count': int(test_cap.get(cv2.CAP_PROP_FRAME_COUNT)),
                'width': int(test_cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
                'height': int(test_cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
                'duration': test_cap.get(cv2.CAP_PROP_FRAME_COUNT) / test_cap.get(cv2.CAP_PROP_FPS) if test_cap.get(cv2.CAP_PROP_FPS) > 0 else 0
            }
            ref_info = {
                'fps': ref_cap.get(cv2.CAP_PROP_FPS),
                'frame_count': int(ref_cap.get(cv2.CAP_PROP_FRAME_COUNT)),
                'width': int(ref_cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
                'height': int(ref_cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
                'duration': ref_cap.get(cv2.CAP_PROP_FRAME_COUNT) / ref_cap.get(cv2.CAP_PROP_FPS) if ref_cap.get(cv2.CAP_PROP_FPS) > 0 else 0
            }

            test_cap.release()
            ref_cap.release()

            # 输出视频信息到日志
            self._log("-"*60, 'INFO')
            self._log("视频信息:", 'INFO')
            self._log(f"  待评测视频:", 'INFO')
            self._log(f"    文件名: {Path(self.test_video_path).name}", 'INFO')
            self._log(f"    帧数: {test_info['frame_count']}", 'INFO')
            self._log(f"    分辨率: {test_info['width']}x{test_info['height']}", 'INFO')
            self._log(f"    帧率: {test_info['fps']:.2f} fps", 'INFO')
            self._log(f"    时长: {test_info['duration']:.2f} 秒", 'INFO')
            self._log(f"  参考视频:", 'INFO')
            self._log(f"    文件名: {Path(self.reference_video_path).name}", 'INFO')
            self._log(f"    帧数: {ref_info['frame_count']}", 'INFO')
            self._log(f"    分辨率: {ref_info['width']}x{ref_info['height']}", 'INFO')
            self._log(f"    帧率: {ref_info['fps']:.2f} fps", 'INFO')
            self._log(f"    时长: {ref_info['duration']:.2f} 秒", 'INFO')
            self._log("-"*60, 'INFO')

            # 获取优化参数
            frame_interval = int(self.frame_interval_var.get())
            scale_factor = float(self.scale_factor_var.get())
            num_threads = int(self.num_threads_var.get())
            batch_size = int(self.batch_size_var.get())
            use_gpu = self.use_gpu_var.get()

            # 获取输出阈值
            try:
                output_threshold = float(self.output_threshold_entry.get())
            except ValueError:
                output_threshold = 0.0
                self._log("输出阈值格式错误，使用默认值 0.0", 'WARNING')

            self._log(f"优化设置: 采样间隔={frame_interval}, 缩放={scale_factor}, 线程数={num_threads}, 每批帧数={batch_size}, 输出阈值={output_threshold}, GPU加速={'启用' if use_gpu else '禁用'}", 'INFO')

            # 获取缩略图选项
            include_frames = self.include_frames_var.get()

            # 创建评估器
            self.evaluator = VideoEvaluator(
                output_dir=str(self.output_dir),
                frame_interval=frame_interval,
                scale_factor=scale_factor,
                num_threads=num_threads,
                batch_size=batch_size,
                output_threshold=output_threshold,
                include_frames=include_frames,
                max_excel_size_mb=100.0,  # Excel文件最大100MB，超过后分文件
                use_gpu=use_gpu
            )

            # 执行评估，传入进度回调函数
            output_file = self.evaluator.evaluate_videos(
                self.test_video_path,
                self.reference_video_path,
                progress_callback=self._update_progress
            )

            # 更新进度
            self.progress['value'] = 100
            self._update_progress_label(0, 0)

            # 显示成功消息
            self._log("="*60, 'SUCCESS')
            self._log("✓ 评估完成!", 'SUCCESS')

            if output_file:
                # 有输出文件
                self._log(f"✓ 结果文件: {output_file}", 'SUCCESS')
                self._log("="*60, 'SUCCESS')

                # 弹出提示
                self.root.after(0, lambda: messagebox.showinfo(
                    "评估完成",
                    f"评估已完成！\n\n结果文件:\n{output_file}"
                ))
            else:
                # 没有输出文件（低于阈值）
                self._log("✓ 平均ΔE*00值低于阈值，未生成输出文件", 'INFO')
                self._log("="*60, 'SUCCESS')

                # 弹出提示
                self.root.after(0, lambda: messagebox.showinfo(
                    "评估完成",
                    "评估已完成！\n\n平均ΔE*00值低于输出阈值，\n未生成输出文件。"
                ))

        except Exception as e:
            error_msg = f"评估失败: {str(e)}"
            self._log(error_msg, 'ERROR')
            self.root.after(0, lambda: messagebox.showerror(
                "评估失败",
                error_msg
            ))

        finally:
            # 恢复按钮状态
            self.is_evaluating = False
            self.root.after(0, self._enable_buttons)
    
    def _enable_buttons(self):
        """启用按钮"""
        self.evaluate_btn.config(state=tk.NORMAL)
        self.clear_btn.config(state=tk.NORMAL)
    
    def _clear_all(self):
        """清空所有输入"""
        self.test_video_path = None
        self.reference_video_path = None
        
        self.test_video_entry.delete(0, tk.END)
        self.ref_video_entry.delete(0, tk.END)
        
        self.progress['value'] = 0
        self._update_progress_label(0, 0)

        self._log("已清空所有输入", 'INFO')

    def _update_progress(self, current: int, total: int):
        """更新进度（回调函数）"""
        def update_ui():
            if total > 0:
                progress_percent = (current / total) * 100
                self.progress['value'] = progress_percent
                self._update_progress_label(current, total)
                
                # 每10帧在日志中输出一次进度，让用户知道程序在运行
                if current % 10 == 0 or current == total:
                    progress_msg = f"正在处理... 已完成 {current}/{total} 帧 ({progress_percent:.1f}%)"
                    self._log(progress_msg, 'INFO')

        self.root.after(0, update_ui)

    def _update_progress_label(self, current: int, total: int):
        """更新进度文字标签"""
        self.progress_label.config(text=f"进度: {current}/{total} 帧")
    
    def _log(self, message: str, level: str = 'INFO'):
        """记录日志"""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_line = f"[{timestamp}] {message}\n"
        
        def update_log():
            self.log_text.insert(tk.END, log_line, level)
            self.log_text.see(tk.END)
        
        self.root.after(0, update_log)
        
        # 同时记录到标准日志
        if level == 'ERROR':
            logger.error(message)
        elif level == 'WARNING':
            logger.warning(message)
        else:
            logger.info(message)
    
    def _exit_app(self):
        """退出应用"""
        if self.is_evaluating:
            if not messagebox.askyesno(
                "确认退出",
                "评估正在进行中，确定要退出吗？"
            ):
                return
        
        self.root.quit()
        self.root.destroy()
    
    def run(self):
        """运行GUI"""
        self._log("ΔE*00 (CIE 2000) 颜色差异评估工具", 'INFO')
        self._log("="*60, 'INFO')
        self._log("使用说明:", 'INFO')
        self._log("1. 选择待评测视频（需要评估的视频）", 'INFO')
        self._log("2. 选择参考视频（标准参考视频）", 'INFO')
        self._log("3. 选择输出目录（可选）", 'INFO')
        self._log("4. 点击'开始评估'按钮", 'INFO')
        self._log("="*60, 'INFO')
        
        self.root.mainloop()


def main():
    """主函数"""
    try:
        app = DeltaEGUI()
        app.run()
    except Exception as e:
        logger.error(f"程序启动失败: {e}")
        messagebox.showerror("错误", f"程序启动失败:\n{str(e)}")
        sys.exit(1)


if __name__ == "__main__":
    main()
