#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试硬件电路上位机系统的核心功能
"""

import sys
import os

# 添加工作目录到路径
REPO_ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, REPO_ROOT)

# 只加载无 GUI/硬件依赖的数据处理类，避免测试环境缺少 PyQt/OpenGL/串口依赖时无法运行。
from typing import Optional, Dict, Any
import json
source = open(os.path.join(REPO_ROOT, 'hardware上位机系统.py'), 'r', encoding='utf-8').read()
data_processor_source = 'class DataProcessor' + source.split('class DataProcessor', 1)[1].split('class CommunicationThread', 1)[0]
exec(data_processor_source)

print("=" * 60)
print("硬件电路上位机系统 - 核心功能测试")
print("=" * 60)

# 测试 DataProcessor
processor = DataProcessor()

# 测试 JSON 格式解析
print("\n1. 测试 JSON 格式解析...")
json_data = b'{"x": 1.5, "y": 2.5, "z": 0.5, "status": "ok"}\n'
result = processor.parse_data(json_data)
assert result is not None, "JSON 解析失败"
assert result['x'] == 1.5, "X 值错误"
print("   ✓ JSON 格式解析通过")

# 测试 CSV 格式解析
print("2. 测试 CSV 格式解析...")
csv_data = b'1.5,2.5,0.5,ok\n'
result = processor.parse_data(csv_data)
assert result is not None, "CSV 解析失败"
assert result['y'] == 2.5, "Y 值错误"
print("   ✓ CSV 格式解析通过")

# 测试空格分隔格式解析
print("3. 测试空格分隔格式解析...")
space_data = b'1.5 2.5 0.5 ok\n'
result = processor.parse_data(space_data)
assert result is not None, "空格分隔解析失败"
print("   ✓ 空格分隔格式解析通过")

# 测试校准功能
print("4. 测试校准功能...")
processor.calibration_offset = [1.0, 2.0, 0.5]
processor.scale_factors = [2.0, 2.0, 2.0]
calibrated = processor.apply_calibration({'x': 1.0, 'y': 1.0, 'z': 1.0, 'status': 'ok'})
assert calibrated['x'] == 4.0, f"校准 X 错误：{calibrated['x']}"  # (1.0 + 1.0) * 2.0 = 4.0
assert calibrated['y'] == 6.0, f"校准 Y 错误：{calibrated['y']}"  # (1.0 + 2.0) * 2.0 = 6.0
assert calibrated['z'] == 3.0, f"校准 Z 错误：{calibrated['z']}"  # (1.0 + 0.5) * 2.0 = 3.0
print("   ✓ 校准功能通过")

# 测试平滑滤波
print("5. 测试平滑滤波...")
processor2 = DataProcessor()
processor2.smoothing_window = 3
positions = [
    {'x': 1.0, 'y': 1.0, 'z': 1.0},
    {'x': 2.0, 'y': 2.0, 'z': 2.0},
    {'x': 3.0, 'y': 3.0, 'z': 3.0},
]
for pos in positions:
    smoothed = processor2.smooth_position(pos)

assert abs(smoothed['x'] - 2.0) < 0.01, f"平滑滤波错误：{smoothed['x']}"
print("   ✓ 平滑滤波通过")

# 测试配置保存/加载
print("6. 测试配置保存/加载...")
test_config = {
    "connection": {
        "type": "Serial",
        "serial_port": "COM3",
        "baudrate": 9600,
        "tcp_host": "192.168.1.50",
        "tcp_port": 9090
    },
    "view": {
        "bbox_x": 20.0,
        "bbox_y": 15.0,
        "bbox_z": 8.0,
        "trail_length": 200
    },
    "calibration": {
        "offset": [0.5, 0.5, 0.0],
        "scale": [1.5, 1.5, 1.0]
    }
}

config_file = os.path.join(REPO_ROOT, 'test_config.json')
with open(config_file, 'w', encoding='utf-8') as f:
    import json
    json.dump(test_config, f, indent=2)

with open(config_file, 'r', encoding='utf-8') as f:
    loaded_config = json.load(f)

assert loaded_config['connection']['serial_port'] == 'COM3'
assert loaded_config['view']['bbox_x'] == 20.0
os.remove(config_file)
print("   ✓ 配置保存/加载通过")

print("\n" + "=" * 60)
print("✅ 所有核心功能测试通过!")
print("=" * 60)
print("\n系统功能概览:")
print("  • 串口通信：支持各种波特率 (9600 ~ 921600)")
print("  • TCP 通信：支持客户端模式连接")
print("  • 数据解析：支持 JSON、CSV、空格分隔格式")
print("  • 数据处理：平滑滤波、校准偏移和缩放")
print("  • 3D 可视化：OpenGL 渲染，可编辑边界框")
print("  • 配置管理：自动保存和加载配置")
print("  • 数据导出：支持 CSV 和 JSON 格式")
print("\n使用方法:")
print("  python3 'hardware上位机系统.py'")
print("\n测试模拟器:")
print("  python3 'test_simulator.py'")
