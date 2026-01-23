#!/usr/bin/env python3
"""
Windows可执行文件打包脚本
使用 PyInstaller 打包成 Windows exe
"""

import PyInstaller.__main__
import os
import sys
from pathlib import Path

def build_exe():
    """打包Windows可执行文件"""

    # 源文件路径
    gui_script = Path(__file__).parent / 'delta_e_2000_gui.py'
    evaluator_script = Path(__file__).parent / 'delta_e_2000_evaluator.py'

    print("开始打包Windows可执行文件...")

    # 打包GUI版本（带界面）
    # 注意：使用--console打包后，双击exe时会显示CMD窗口
    # 如果仍无CMD窗口，请尝试在CMD中运行exe，或查看dist目录下的.spec文件手动调整
    PyInstaller.__main__.run([
        str(gui_script),
        '--name=DeltaE00_Evaluator',
        '--console',  # 启用控制台窗口，双击exe时会显示CMD窗口
        '--onefile',  # 打包成单个exe文件
        '--icon=NONE',  # 如果有icon.ico可以指定
        '--clean',
        '--noconfirm',
        '--add-data=delta_e_2000_evaluator.py:.',
        '--hidden-import=cv2',
        '--hidden-import=numpy',
        '--hidden-import=pandas',
        '--hidden-import=openpyxl',
        '--collect-all=cv2',
        '--collect-all=numpy',
        '--hidden-import=torch',  # PyTorch（GPU加速，可选）
        '--collect-all=torch',
    ])

    print("\n" + "="*60)
    print("✓ GUI版本打包完成！")
    print(f"✓ 可执行文件位置: dist/DeltaE00_Evaluator.exe")
    print("="*60 + "\n")

    # 打包命令行版本（可选）
    print("打包命令行版本...")
    PyInstaller.__main__.run([
        str(evaluator_script),
        '--name=delta_e_2000_evaluator_cli',
        '--console',  # 控制台程序
        '--onefile',
        '--clean',
        '--noconfirm',
        '--hidden-import=cv2',
        '--hidden-import=numpy',
        '--hidden-import=pandas',
        '--hidden-import=openpyxl',
        '--collect-all=cv2',
        '--collect-all=numpy',
    ])

    print("\n" + "="*60)
    print("✓ 命令行版本打包完成！")
    print(f"✓ 可执行文件位置: dist/delta_e_2000_evaluator_cli.exe")
    print("="*60 + "\n")

    print("\n所有打包任务完成！")
    print("\n使用说明:")
    print("  GUI版本: 双击 dist/DeltaE00_Evaluator.exe 运行")
    print("    注意: 双击exe会自动打开控制台窗口，显示实时日志")
    print("  CLI版本: 在命令行执行:")
    print("    delta_e_2000_evaluator_cli.exe --test video1.mp4 --reference video2.mp4")


if __name__ == '__main__':
    try:
        # 检查PyInstaller是否安装
        import PyInstaller
    except ImportError:
        print("错误: 未安装 PyInstaller")
        print("请执行: pip install pyinstaller")
        sys.exit(1)

    build_exe()
