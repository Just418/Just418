#!/usr/bin/env python3
"""
生成测试视频用于多线程性能测试
"""

import cv2
import numpy as np
import os
from pathlib import Path

def generate_test_video(output_path, duration=10, fps=30, resolution=(1280, 720)):
    """
    生成测试视频

    参数:
        output_path: 输出视频路径
        duration: 视频时长（秒）
        fps: 帧率
        resolution: 分辨率 (width, height)
    """
    width, height = resolution
    total_frames = duration * fps

    # 创建视频写入器
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(output_path, fourcc, fps, resolution)

    print(f"生成测试视频: {output_path}")
    print(f"  分辨率: {width}x{height}")
    print(f"  时长: {duration}秒")
    print(f"  帧数: {total_frames}")

    for frame_idx in range(total_frames):
        # 生成渐变变化的图像
        t = frame_idx / fps  # 时间（秒）

        # 创建渐变背景
        img = np.zeros((height, width, 3), dtype=np.uint8)

        # RGB 渐变
        for y in range(height):
            for x in range(width):
                r = int(127 + 127 * np.sin(2 * np.pi * (x / width + t)))
                g = int(127 + 127 * np.sin(2 * np.pi * (y / height + t * 0.7)))
                b = int(127 + 127 * np.sin(2 * np.pi * (x / width + y / height + t * 0.5)))
                img[y, x] = [b, g, r]

        # 添加帧号文字
        text = f"Frame: {frame_idx + 1}/{total_frames}"
        cv2.putText(img, text, (50, 50), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)

        # 写入帧
        out.write(img)

        # 进度显示
        if (frame_idx + 1) % 30 == 0:
            print(f"进度: {frame_idx + 1}/{total_frames} ({(frame_idx + 1) / total_frames * 100:.1f}%)")

    out.release()
    print(f"✓ 视频生成完成: {output_path}")

def generate_test_video_pair():
    """生成一对测试视频（原始视频和参考视频）"""
    output_dir = Path("./test_videos")
    output_dir.mkdir(exist_ok=True)

    # 生成测试视频
    test_video = output_dir / "test_720p.mp4"
    generate_test_video(str(test_video), duration=10, fps=30, resolution=(1280, 720))

    # 生成参考视频（稍有不同的图案）
    ref_video = output_dir / "reference_720p.mp4"
    generate_test_video(str(ref_video), duration=10, fps=30, resolution=(1280, 720))

    print("\n✓ 测试视频生成完成！")
    print(f"  待评测视频: {test_video}")
    print(f"  参考视频: {ref_video}")

    return test_video, ref_video

if __name__ == "__main__":
    generate_test_video_pair()
