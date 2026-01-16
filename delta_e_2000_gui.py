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

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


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
        self.root.geometry("800x700")
        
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
        
        # 参考视频
        ttk.Label(files_frame, text="参考视频:").grid(row=1, column=0, sticky=tk.W, pady=5)
        self.ref_video_entry = ttk.Entry(files_frame, width=60)
        self.ref_video_entry.grid(row=1, column=1, padx=5, pady=5, sticky=(tk.W, tk.E))
        ttk.Button(files_frame, text="浏览...", 
                  command=self._select_reference_video).grid(row=1, column=2, padx=5, pady=5)
        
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
        
        # ============ 控制按钮区域 ============
        control_frame = ttk.Frame(main_frame)
        control_frame.grid(row=3, column=0, pady=(0, 10))
        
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
        self.progress.grid(row=4, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        
        # ============ 日志输出区域 ============
        log_frame = ttk.LabelFrame(main_frame, text="评估日志", padding="10")
        log_frame.grid(row=5, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)
        main_frame.rowconfigure(5, weight=1)
        
        self.log_text = scrolledtext.ScrolledText(
            log_frame,
            height=15,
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
            
            # 创建评估器
            self.evaluator = VideoEvaluator(output_dir=str(self.output_dir))
            
            # 执行评估
            output_file = self.evaluator.evaluate_videos(
                self.test_video_path,
                self.reference_video_path
            )
            
            # 更新进度
            self.progress['value'] = 100
            
            # 显示成功消息
            self._log("="*60, 'SUCCESS')
            self._log("✓ 评估完成!", 'SUCCESS')
            self._log(f"✓ 结果文件: {output_file}", 'SUCCESS')
            self._log("="*60, 'SUCCESS')
            
            # 弹出提示
            self.root.after(0, lambda: messagebox.showinfo(
                "评估完成",
                f"评估已完成！\n\n结果文件:\n{output_file}"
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
        
        self._log("已清空所有输入", 'INFO')
    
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
