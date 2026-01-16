# ΔE*00 (CIE 2000) 颜色差异评估工具

基于CIE 2000标准的视频颜色差异评估工具，支持Windows和Ubuntu平台。

## 功能特点

- ✓ 支持 Windows 和 Ubuntu 跨平台运行
- ✓ 使用 ΔE*00 (CIE 2000) 算法计算颜色差异
- ✓ 提供命令行和图形界面两种使用方式
- ✓ 支持视频逐帧评估
- ✓ 自动处理不同长度视频（以较短为准）
- ✓ 输出详细的Excel评估报告

## 安装依赖

```bash
pip install opencv-python numpy pandas openpyxl
```

## 使用方法

### 方式一：命令行模式

```bash
# 基本用法
python delta_e_2000_evaluator.py --test 待评测视频.mp4 --reference 参考视频.mp4

# 指定输出目录
python delta_e_2000_evaluator.py --test 待评测视频.mp4 --reference 参考视频.mp4 --output ./results

# 查看帮助
python delta_e_2000_evaluator.py --help
```

### 方式二：图形界面模式

```bash
python delta_e_2000_evaluator.py --gui
```

或直接运行GUI模块：

```bash
python delta_e_2000_gui.py
```

## 输出格式

评估结果会生成一个Excel文件，包含以下工作表：

1. **帧级评估结果** - 每一帧的详细数据
   - 时间(秒): 帧的时间戳
   - 帧号: 帧的序号
   - ΔE*00值: 该帧的颜色差异分数

2. **统计信息** - 整体评估统计
   - 总帧数
   - 平均ΔE*00值
   - 最大/最小ΔE*00值
   - 中位数ΔE*00值
   - 标准差

3. **视频信息** - 输入视频的详细信息

## ΔE*00 值解释

| ΔE*00值 | 颜色差异程度 | 说明 |
|---------|-------------|------|
| 0-1.0   | 几乎无法察觉 | 人眼难以区分 |
| 1.0-2.0 | 可察觉       | 观察条件好时可见 |
| 2.0-3.5 | 明显差异     | 不影响整体观感 |
| 3.5-5.0 | 明显差异     | 颜色差异较明显 |
| >5.0    | 非常明显     | 颜色差异非常显著 |

## 支持的视频格式

- MP4
- AVI
- MOV
- MKV
- TS
- M2TS

## 示例

### Windows 示例

```cmd
python delta_e_2000_evaluator.py --test C:\Videos\test.mp4 --reference C:\Videos\reference.mp4 --output C:\Results
```

### Linux/Ubuntu 示例

```bash
python delta_e_2000_evaluator.py --test /home/user/videos/test.mp4 --reference /home/user/videos/reference.mp4 --output /home/user/results
```

## 注意事项

1. 视频长度不一致时，工具会自动以较短视频的帧数为基准进行评估
2. 如果两视频分辨率不同，会自动将参考视频缩放至待评测视频的尺寸
3. 评估过程可能需要一定时间，请耐心等待
4. 建议使用相同帧率的视频进行评估以获得最佳结果

## 技术细节

- **色彩空间转换**: RGB → CIELAB
- **颜色差异算法**: ΔE*00 (CIE 2000)
- **评估粒度**: 逐帧评估，计算每帧的平均ΔE*00值

## 许可证

MIT License
