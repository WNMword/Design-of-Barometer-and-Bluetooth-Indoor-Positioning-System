#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
硬件电路上位机系统
Hardware Circuit Upper Computer System

功能特性:
1. 支持串口和TCP连接下位机
2. 获取状态并准确处理数据进行定位
3. 美观的界面设计
4. 三维立体图形内显示定位（可编辑大小）
5. 设置项与配置具有记忆功能
"""

import sys
import json
import os
import time
import threading
from datetime import datetime
from typing import Optional, Dict, Any, List, Tuple

import numpy as np
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QGridLayout, QLabel, QPushButton, QLineEdit, QComboBox,
    QSpinBox, QDoubleSpinBox, QGroupBox, QTabWidget, QTextEdit,
    QFileDialog, QMessageBox, QSystemTrayIcon, QMenu, QAction,
    QCheckBox, QSlider, QFormLayout, QFrame, QSplitter, QStatusBar,
    QToolBar, QDialog, QDialogButtonBox, QProgressBar
)
from PyQt5.QtCore import (
    Qt, QTimer, QThread, pyqtSignal, QObject, QSettings, 
    QMetaObject, Q_ARG, QSize, QPoint
)
from PyQt5.QtGui import (
    QFont, QColor, QIcon, QPalette, QBrush, QPixmap, QPainter,
    QLinearGradient, QRadialGradient, QConicalGradient
)
import pyqtgraph as pg
import pyqtgraph.opengl as gl
import serial
import serial.tools.list_ports


class DataProcessor:
    """数据处理类 - 负责解析和定位计算"""
    
    def __init__(self):
        self.position_buffer = []
        self.smoothing_window = 5
        self.calibration_offset = [0.0, 0.0, 0.0]
        self.scale_factors = [1.0, 1.0, 1.0]
        
    def parse_data(self, raw_data: bytes) -> Optional[Dict[str, Any]]:
        """解析原始数据"""
        try:
            # 支持多种数据格式
            data_str = raw_data.decode('utf-8', errors='ignore').strip()
            
            # 格式1: JSON格式 {"x": 1.0, "y": 2.0, "z": 3.0, "status": "ok"}
            if data_str.startswith('{') and data_str.endswith('}'):
                return json.loads(data_str)
            
            # 格式2: CSV格式 x,y,z,status
            parts = data_str.split(',')
            if len(parts) >= 3:
                try:
                    x = float(parts[0])
                    y = float(parts[1])
                    z = float(parts[2])
                    status = parts[3] if len(parts) > 3 else "ok"
                    return {"x": x, "y": y, "z": z, "status": status}
                except ValueError:
                    pass
            
            # 格式3: 空格分隔 x y z
            parts = data_str.split()
            if len(parts) >= 3:
                try:
                    x = float(parts[0])
                    y = float(parts[1])
                    z = float(parts[2])
                    status = parts[3] if len(parts) > 3 else "ok"
                    return {"x": x, "y": y, "z": z, "status": status}
                except ValueError:
                    pass
                    
        except Exception as e:
            print(f"数据解析错误：{e}")
        
        return None
    
    def apply_calibration(self, position: Dict[str, float]) -> Dict[str, float]:
        """应用校准和缩放"""
        return {
            "x": (position.get("x", 0) + self.calibration_offset[0]) * self.scale_factors[0],
            "y": (position.get("y", 0) + self.calibration_offset[1]) * self.scale_factors[1],
            "z": (position.get("z", 0) + self.calibration_offset[2]) * self.scale_factors[2],
            "status": position.get("status", "unknown")
        }
    
    def smooth_position(self, position: Dict[str, float]) -> Dict[str, float]:
        """位置平滑滤波"""
        self.position_buffer.append(position)
        if len(self.position_buffer) > self.smoothing_window:
            self.position_buffer.pop(0)
        
        if len(self.position_buffer) < 2:
            return position
        
        avg_x = sum(p.get("x", 0) for p in self.position_buffer) / len(self.position_buffer)
        avg_y = sum(p.get("y", 0) for p in self.position_buffer) / len(self.position_buffer)
        avg_z = sum(p.get("z", 0) for p in self.position_buffer) / len(self.position_buffer)
        
        return {
            "x": avg_x,
            "y": avg_y,
            "z": avg_z,
            "status": position.get("status", "unknown")
        }


class CommunicationThread(QThread):
    """通信线程 - 处理串口/TCP通信"""
    
    data_received = pyqtSignal(dict)
    status_update = pyqtSignal(str)
    error_occurred = pyqtSignal(str)
    connected = pyqtSignal(bool)
    
    def __init__(self, conn_type: str = "serial"):
        super().__init__()
        self.conn_type = conn_type
        self.serial_port = None
        self.tcp_socket = None
        self.running = False
        self.host = "192.168.1.100"
        self.port = 8080
        self.serial_config = {
            "port": "COM1",
            "baudrate": 115200,
            "timeout": 1
        }
        self.data_processor = DataProcessor()
        
    def setup_serial(self, port: str, baudrate: int):
        """配置串口参数"""
        self.serial_config["port"] = port
        self.serial_config["baudrate"] = baudrate
        
    def setup_tcp(self, host: str, port: int):
        """配置TCP参数"""
        self.host = host
        self.port = port

    def setup_calibration(self, offset: List[float], scale: List[float]):
        """配置定位校准参数"""
        if len(offset) >= 3:
            self.data_processor.calibration_offset = [float(offset[0]), float(offset[1]), float(offset[2])]
        if len(scale) >= 3:
            self.data_processor.scale_factors = [float(scale[0]), float(scale[1]), float(scale[2])]
        
    def connect(self) -> bool:
        """建立连接"""
        try:
            if self.conn_type == "serial":
                self.serial_port = serial.Serial(
                    port=self.serial_config["port"],
                    baudrate=self.serial_config["baudrate"],
                    timeout=self.serial_config["timeout"]
                )
                self.status_update.emit(f"串口连接成功：{self.serial_config['port']} @ {self.serial_config['baudrate']}")
            else:
                import socket
                self.tcp_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                self.tcp_socket.settimeout(5)
                self.tcp_socket.connect((self.host, self.port))
                self.tcp_socket.setblocking(False)
                self.status_update.emit(f"TCP连接成功：{self.host}:{self.port}")
            
            self.connected.emit(True)
            return True
        except Exception as e:
            self.error_occurred.emit(f"连接失败：{str(e)}")
            self.connected.emit(False)
            return False
    
    def disconnect(self):
        """断开连接"""
        self.running = False
        try:
            if self.serial_port:
                self.serial_port.close()
                self.serial_port = None
            if self.tcp_socket:
                self.tcp_socket.close()
                self.tcp_socket = None
            self.status_update.emit("已断开连接")
            self.connected.emit(False)
        except Exception as e:
            self.error_occurred.emit(f"断开连接错误：{str(e)}")
    
    def send_data(self, data: bytes):
        """发送数据"""
        try:
            if self.serial_port:
                self.serial_port.write(data)
            elif self.tcp_socket:
                self.tcp_socket.sendall(data)
        except Exception as e:
            self.error_occurred.emit(f"发送失败：{str(e)}")
    
    def run(self):
        """运行通信循环"""
        self.running = True
        buffer = b""
        
        while self.running:
            try:
                if self.serial_port and self.serial_port.is_open:
                    if self.serial_port.in_waiting > 0:
                        data = self.serial_port.read(self.serial_port.in_waiting)
                        buffer = self._process_buffer(buffer + data)
                
                elif self.tcp_socket:
                    try:
                        data = self.tcp_socket.recv(4096)
                        if data:
                            buffer = self._process_buffer(buffer + data)
                        else:
                            self.status_update.emit("TCP连接已关闭")
                            break
                        time.sleep(0.01)
                    except BlockingIOError:
                        time.sleep(0.01)
                    except Exception as e:
                        if self.running:
                            self.error_occurred.emit(f"TCP读取错误：{str(e)}")
                        break
                else:
                    time.sleep(0.1)
                    
            except Exception as e:
                if self.running:
                    self.error_occurred.emit(f"通信错误：{str(e)}")
                time.sleep(0.1)
    
    def _process_buffer(self, buffer: bytes) -> bytes:
        """处理接收缓冲区，保留未换行的半包数据。"""
        lines = buffer.split(b'\n')
        remainder = lines[-1] if not buffer.endswith(b'\n') else b""
        complete_lines = lines[:-1] if remainder else lines

        for line in complete_lines:
            line = line.strip()
            if line:
                parsed = self.data_processor.parse_data(line)
                if parsed:
                    calibrated = self.data_processor.apply_calibration(parsed)
                    smoothed = self.data_processor.smooth_position(calibrated)
                    self.data_received.emit(smoothed)

        return remainder


class GLViewWidget(gl.GLViewWidget):
    """增强的3D视图控件"""
    
    position_changed = pyqtSignal(float, float, float)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(600, 500)
        self.setup_scene()
        
    def setup_scene(self):
        """设置3D场景"""
        # 设置背景色
        self.setBackgroundColor('k')
        
        # 添加网格
        grid = gl.GLGridItem()
        grid.setSize(x=20, y=20, z=20)
        grid.setSpacing(x=1, y=1, z=1)
        self.addItem(grid)
        
        # 添加坐标轴
        axis = gl.GLAxisItem()
        axis.setSize(x=10, y=10, z=10)
        self.addItem(axis)
        
        # 创建边界框（可编辑大小）
        self.bbox_size = [10.0, 10.0, 10.0]
        self.update_bbox()
        
        # 创建定位点
        self.position_marker = gl.GLScatterPlotItem(
            pos=np.array([[0, 0, 0]]),
            size=[20],
            color=[1, 0, 0, 1],
            pxMode=True
        )
        self.addItem(self.position_marker)
        
        # 添加轨迹线
        self.trajectory = []
        self.trajectory_limit = 100
        self.trajectory_item = gl.GLLinePlotItem(
            pos=np.array(self.trajectory),
            color=[0, 1, 0, 1],
            width=2
        )
        self.addItem(self.trajectory_item)
        
        # 添加标签
        self.label_item = gl.GLTextItem(
            pos=[0, 0, 0],
            text="Position: (0, 0, 0)",
            color=(1, 1, 1, 1)
        )
        self.addItem(self.label_item)
        
        # 设置相机视角
        self.setCameraPosition(distance=30, elevation=30, azimuth=45)
    
    def update_bbox(self):
        """更新边界框"""
        # 移除旧边界框
        if hasattr(self, 'bbox_item'):
            self.removeItem(self.bbox_item)
        
        # 创建新边界框
        x, y, z = self.bbox_size
        lines = [
            # 底面
            [[-x/2, -y/2, -z/2], [x/2, -y/2, -z/2]],
            [[x/2, -y/2, -z/2], [x/2, y/2, -z/2]],
            [[x/2, y/2, -z/2], [-x/2, y/2, -z/2]],
            [[-x/2, y/2, -z/2], [-x/2, -y/2, -z/2]],
            # 顶面
            [[-x/2, -y/2, z/2], [x/2, -y/2, z/2]],
            [[x/2, -y/2, z/2], [x/2, y/2, z/2]],
            [[x/2, y/2, z/2], [-x/2, y/2, z/2]],
            [[-x/2, y/2, z/2], [-x/2, -y/2, z/2]],
            # 垂直边
            [[-x/2, -y/2, -z/2], [-x/2, -y/2, z/2]],
            [[x/2, -y/2, -z/2], [x/2, -y/2, z/2]],
            [[x/2, y/2, -z/2], [x/2, y/2, z/2]],
            [[-x/2, y/2, -z/2], [-x/2, y/2, z/2]],
        ]
        
        self.bbox_item = gl.GLLinePlotItem(
            pos=np.array(lines),
            color=[0.3, 0.3, 1, 0.5],
            width=1,
            antialias=True
        )
        self.addItem(self.bbox_item)
    
    def update_position(self, x: float, y: float, z: float, status: str = ""):
        """更新定位点位置"""
        # 更新标记位置
        self.position_marker.setData(pos=np.array([[x, y, z]]))
        
        # 更新轨迹
        self.trajectory.append([x, y, z])
        if len(self.trajectory) > self.trajectory_limit:
            self.trajectory = self.trajectory[-self.trajectory_limit:]
        self.trajectory_item.setData(pos=np.array(self.trajectory))
        
        # 更新标签
        self.label_item.setText(f"Pos: ({x:.2f}, {y:.2f}, {z:.2f})\n{status}")
        self.label_item.setPosition(x, y, z + 0.5)
        
        self.position_changed.emit(x, y, z)
    
    def set_bbox_size(self, x: float, y: float, z: float):
        """设置边界框大小"""
        self.bbox_size = [x, y, z]
        self.update_bbox()

    def set_trajectory_limit(self, limit: int):
        """设置轨迹点保留数量"""
        self.trajectory_limit = max(1, int(limit))
        if len(self.trajectory) > self.trajectory_limit:
            self.trajectory = self.trajectory[-self.trajectory_limit:]
            self.trajectory_item.setData(pos=np.array(self.trajectory))
    
    def clear_trajectory(self):
        """清除轨迹"""
        self.trajectory = []
        self.trajectory_item.setData(pos=np.array(self.trajectory))


class SettingsDialog(QDialog):
    """设置对话框"""
    
    def __init__(self, config: Dict[str, Any], parent=None):
        super().__init__(parent)
        self.setWindowTitle("系统设置")
        self.setMinimumWidth(500)
        self.config = config.copy()
        self.setup_ui()
        self.load_config()
    
    def setup_ui(self):
        layout = QVBoxLayout(self)
        
        # 连接设置
        conn_group = QGroupBox("连接设置")
        conn_layout = QFormLayout()
        
        self.conn_type = QComboBox()
        self.conn_type.addItems(["Serial", "TCP"])
        conn_layout.addRow("连接类型:", self.conn_type)
        
        self.serial_port = QLineEdit()
        self.serial_port.setPlaceholderText("COM1")
        conn_layout.addRow("串口端口:", self.serial_port)
        
        self.baudrate = QSpinBox()
        self.baudrate.setRange(1200, 921600)
        self.baudrate.setValue(115200)
        conn_layout.addRow("波特率:", self.baudrate)
        
        self.tcp_host = QLineEdit()
        self.tcp_host.setPlaceholderText("192.168.1.100")
        conn_layout.addRow("TCP主机:", self.tcp_host)
        
        self.tcp_port = QSpinBox()
        self.tcp_port.setRange(1, 65535)
        self.tcp_port.setValue(8080)
        conn_layout.addRow("TCP端口:", self.tcp_port)
        
        conn_group.setLayout(conn_layout)
        layout.addWidget(conn_group)
        
        # 3D视图设置
        view_group = QGroupBox("3D视图设置")
        view_layout = QFormLayout()
        
        self.bbox_x = QDoubleSpinBox()
        self.bbox_x.setRange(0.1, 1000)
        self.bbox_x.setValue(10.0)
        view_layout.addRow("X轴范围:", self.bbox_x)
        
        self.bbox_y = QDoubleSpinBox()
        self.bbox_y.setRange(0.1, 1000)
        self.bbox_y.setValue(10.0)
        view_layout.addRow("Y轴范围:", self.bbox_y)
        
        self.bbox_z = QDoubleSpinBox()
        self.bbox_z.setRange(0.1, 1000)
        self.bbox_z.setValue(10.0)
        view_layout.addRow("Z轴范围:", self.bbox_z)
        
        self.trail_length = QSpinBox()
        self.trail_length.setRange(10, 1000)
        self.trail_length.setValue(100)
        view_layout.addRow("轨迹长度:", self.trail_length)
        
        view_group.setLayout(view_layout)
        layout.addWidget(view_group)
        
        # 校准设置
        calib_group = QGroupBox("校准设置")
        calib_layout = QFormLayout()
        
        self.offset_x = QDoubleSpinBox()
        self.offset_x.setRange(-1000, 1000)
        self.offset_x.setValue(0.0)
        calib_layout.addRow("X偏移:", self.offset_x)
        
        self.offset_y = QDoubleSpinBox()
        self.offset_y.setRange(-1000, 1000)
        self.offset_y.setValue(0.0)
        calib_layout.addRow("Y偏移:", self.offset_y)
        
        self.offset_z = QDoubleSpinBox()
        self.offset_z.setRange(-1000, 1000)
        self.offset_z.setValue(0.0)
        calib_layout.addRow("Z偏移:", self.offset_z)
        
        self.scale_x = QDoubleSpinBox()
        self.scale_x.setRange(0.01, 100)
        self.scale_x.setValue(1.0)
        calib_layout.addRow("X缩放:", self.scale_x)
        
        self.scale_y = QDoubleSpinBox()
        self.scale_y.setRange(0.01, 100)
        self.scale_y.setValue(1.0)
        calib_layout.addRow("Y缩放:", self.scale_y)
        
        self.scale_z = QDoubleSpinBox()
        self.scale_z.setRange(0.01, 100)
        self.scale_z.setValue(1.0)
        calib_layout.addRow("Z缩放:", self.scale_z)
        
        calib_group.setLayout(calib_layout)
        layout.addWidget(calib_group)
        
        # 按钮
        button_box = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel | QDialogButtonBox.RestoreDefaults
        )
        button_box.accepted.connect(self.accept)
        button_box.rejected.connect(self.reject)
        button_box.button(QDialogButtonBox.RestoreDefaults).clicked.connect(self.restore_defaults)
        layout.addWidget(button_box)
    
    def load_config(self):
        """加载配置"""
        # 连接设置
        conn = self.config.get("connection", {})
        self.conn_type.setCurrentText(conn.get("type", "Serial"))
        self.serial_port.setText(conn.get("serial_port", "COM1"))
        self.baudrate.setValue(conn.get("baudrate", 115200))
        self.tcp_host.setText(conn.get("tcp_host", "192.168.1.100"))
        self.tcp_port.setValue(conn.get("tcp_port", 8080))
        
        # 视图设置
        view = self.config.get("view", {})
        self.bbox_x.setValue(view.get("bbox_x", 10.0))
        self.bbox_y.setValue(view.get("bbox_y", 10.0))
        self.bbox_z.setValue(view.get("bbox_z", 10.0))
        self.trail_length.setValue(view.get("trail_length", 100))
        
        # 校准设置
        calib = self.config.get("calibration", {})
        offset = calib.get("offset", [0, 0, 0])
        scale = calib.get("scale", [1, 1, 1])
        self.offset_x.setValue(offset[0])
        self.offset_y.setValue(offset[1])
        self.offset_z.setValue(offset[2])
        self.scale_x.setValue(scale[0])
        self.scale_y.setValue(scale[1])
        self.scale_z.setValue(scale[2])
    
    def get_config(self) -> Dict[str, Any]:
        """获取配置"""
        return {
            "connection": {
                "type": self.conn_type.currentText(),
                "serial_port": self.serial_port.text(),
                "baudrate": self.baudrate.value(),
                "tcp_host": self.tcp_host.text(),
                "tcp_port": self.tcp_port.value()
            },
            "view": {
                "bbox_x": self.bbox_x.value(),
                "bbox_y": self.bbox_y.value(),
                "bbox_z": self.bbox_z.value(),
                "trail_length": self.trail_length.value()
            },
            "calibration": {
                "offset": [
                    self.offset_x.value(),
                    self.offset_y.value(),
                    self.offset_z.value()
                ],
                "scale": [
                    self.scale_x.value(),
                    self.scale_y.value(),
                    self.scale_z.value()
                ]
            }
        }
    
    def restore_defaults(self):
        """恢复默认设置"""
        default_config = {
            "connection": {
                "type": "Serial",
                "serial_port": "COM1",
                "baudrate": 115200,
                "tcp_host": "192.168.1.100",
                "tcp_port": 8080
            },
            "view": {
                "bbox_x": 10.0,
                "bbox_y": 10.0,
                "bbox_z": 10.0,
                "trail_length": 100
            },
            "calibration": {
                "offset": [0, 0, 0],
                "scale": [1, 1, 1]
            }
        }
        self.config = default_config
        self.load_config()


class MainWindow(QMainWindow):
    """主窗口"""
    
    def __init__(self):
        super().__init__()
        self.config_file = "system_config.json"
        self.config = self.load_config()
        self.comm_thread = None
        self.current_position = {"x": 0, "y": 0, "z": 0, "status": ""}
        self.data_count = 0
        self.start_time = datetime.now()
        
        self.setup_ui()
        self.apply_config()
        self.show()
    
    def setup_ui(self):
        """设置用户界面"""
        self.setWindowTitle("硬件电路上位机系统 - 室内定位")
        self.setMinimumSize(1400, 900)
        
        # 应用样式
        self.apply_stylesheet()
        
        # 创建中央部件
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)
        
        # 创建分割器
        splitter = QSplitter(Qt.Horizontal)
        main_layout.addWidget(splitter)
        
        # 左侧面板 - 3D视图
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)
        
        # 3D视图
        self.gl_view = GLViewWidget()
        self.gl_view.position_changed.connect(self.on_position_changed)
        left_layout.addWidget(self.gl_view)
        
        # 位置信息面板
        info_frame = QFrame()
        info_frame.setMaximumHeight(150)
        info_layout = QGridLayout(info_frame)
        
        self.x_label = QLabel("X: 0.00")
        self.x_label.setStyleSheet("font-size: 18px; font-weight: bold; color: #FF6B6B;")
        info_layout.addWidget(self.x_label, 0, 0)
        
        self.y_label = QLabel("Y: 0.00")
        self.y_label.setStyleSheet("font-size: 18px; font-weight: bold; color: #4ECDC4;")
        info_layout.addWidget(self.y_label, 0, 1)
        
        self.z_label = QLabel("Z: 0.00")
        self.z_label.setStyleSheet("font-size: 18px; font-weight: bold; color: #FFE66D;")
        info_layout.addWidget(self.z_label, 0, 2)
        
        self.status_label = QLabel("状态：未连接")
        self.status_label.setStyleSheet("font-size: 16px; color: #95A5A6;")
        info_layout.addWidget(self.status_label, 1, 0, 1, 3)
        
        left_layout.addWidget(info_frame)
        
        splitter.addWidget(left_panel)
        
        # 右侧面板 - 控制和日志
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(10, 10, 10, 10)
        
        # 控制面板
        control_group = QGroupBox("连接控制")
        control_layout = QFormLayout()
        
        # 连接类型选择
        self.conn_type_combo = QComboBox()
        self.conn_type_combo.addItems(["Serial", "TCP"])
        self.conn_type_combo.currentTextChanged.connect(self.on_conn_type_changed)
        control_layout.addRow("连接类型:", self.conn_type_combo)
        
        # 串口设置
        self.serial_port_combo = QComboBox()
        self.refresh_serial_ports()
        control_layout.addRow("串口:", self.serial_port_combo)
        
        self.baudrate_combo = QComboBox()
        self.baudrate_combo.addItems(["9600", "19200", "38400", "57600", "115200", "230400", "460800", "921600"])
        self.baudrate_combo.setCurrentText("115200")
        control_layout.addRow("波特率:", self.baudrate_combo)
        
        # TCP设置
        tcp_layout = QHBoxLayout()
        self.tcp_host_edit = QLineEdit("192.168.1.100")
        self.tcp_port_spin = QSpinBox()
        self.tcp_port_spin.setRange(1, 65535)
        self.tcp_port_spin.setValue(8080)
        tcp_layout.addWidget(self.tcp_host_edit)
        tcp_layout.addWidget(QLabel(":"))
        tcp_layout.addWidget(self.tcp_port_spin)
        control_layout.addRow("TCP地址:", tcp_layout)
        
        # 连接按钮
        self.connect_btn = QPushButton("连接")
        self.connect_btn.clicked.connect(self.toggle_connection)
        self.connect_btn.setStyleSheet("""
            QPushButton {
                background-color: #2ECC71;
                color: white;
                padding: 10px 20px;
                border-radius: 5px;
                font-size: 14px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #27AE60;
            }
            QPushButton:disabled {
                background-color: #95A5A6;
            }
        """)
        control_layout.addRow("", self.connect_btn)
        
        control_group.setLayout(control_layout)
        right_layout.addWidget(control_group)
        
        # 操作按钮组
        action_group = QGroupBox("操作")
        action_layout = QHBoxLayout()
        
        self.settings_btn = QPushButton("⚙ 设置")
        self.settings_btn.clicked.connect(self.open_settings)
        action_layout.addWidget(self.settings_btn)
        
        self.clear_traj_btn = QPushButton("🗑 清除轨迹")
        self.clear_traj_btn.clicked.connect(self.clear_trajectory)
        action_layout.addWidget(self.clear_traj_btn)
        
        self.export_btn = QPushButton("💾 导出数据")
        self.export_btn.clicked.connect(self.export_data)
        action_layout.addWidget(self.export_btn)
        
        action_group.setLayout(action_layout)
        right_layout.addWidget(action_group)
        
        # 统计信息
        stats_group = QGroupBox("统计信息")
        stats_layout = QFormLayout()
        
        self.data_count_label = QLabel("0")
        stats_layout.addRow("数据点数:", self.data_count_label)
        
        self.duration_label = QLabel("00:00:00")
        stats_layout.addRow("运行时间:", self.duration_label)
        
        self.avg_rate_label = QLabel("0 Hz")
        stats_layout.addRow("平均速率:", self.avg_rate_label)
        
        stats_group.setLayout(stats_layout)
        right_layout.addWidget(stats_group)
        
        # 日志区域
        log_group = QGroupBox("通信日志")
        log_layout = QVBoxLayout()
        
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setFont(QFont("Consolas", 9))
        log_layout.addWidget(self.log_text)
        
        # 日志控制
        log_control = QHBoxLayout()
        self.auto_scroll_check = QCheckBox("自动滚动")
        self.auto_scroll_check.setChecked(True)
        log_control.addWidget(self.auto_scroll_check)
        
        self.clear_log_btn = QPushButton("清空日志")
        self.clear_log_btn.clicked.connect(self.log_text.clear)
        log_control.addWidget(self.clear_log_btn)
        
        log_control.addStretch()
        log_layout.addLayout(log_control)
        
        log_group.setLayout(log_layout)
        right_layout.addWidget(log_group, stretch=1)
        
        splitter.addWidget(right_panel)
        
        # 设置分割比例
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 1)
        
        # 状态栏
        self.statusBar().showMessage("就绪")
        
        # 工具栏
        toolbar = QToolBar("主工具栏")
        toolbar.setIconSize(QSize(24, 24))
        self.addToolBar(toolbar)
        
        # 定时器
        self.stats_timer = QTimer()
        self.stats_timer.timeout.connect(self.update_stats)
        self.stats_timer.start(1000)
    
    def apply_stylesheet(self):
        """应用样式表"""
        self.setStyleSheet("""
            QMainWindow {
                background-color: #1a1a2e;
            }
            QGroupBox {
                font-size: 14px;
                font-weight: bold;
                color: #EAEAEA;
                border: 2px solid #16213e;
                border-radius: 10px;
                margin-top: 10px;
                padding-top: 10px;
                background-color: #0f3460;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 15px;
                padding: 0 10px;
                color: #E94560;
            }
            QLabel {
                color: #EAEAEA;
            }
            QComboBox, QSpinBox, QDoubleSpinBox, QLineEdit {
                background-color: #16213e;
                color: #EAEAEA;
                border: 1px solid #0f3460;
                border-radius: 5px;
                padding: 5px;
            }
            QComboBox::drop-down {
                border: none;
                width: 20px;
            }
            QComboBox::down-arrow {
                image: none;
                border-left: 5px solid transparent;
                border-right: 5px solid transparent;
                border-top: 8px solid #E94560;
                margin-right: 5px;
            }
            QTextEdit {
                background-color: #0a0a15;
                color: #00ff00;
                border: 1px solid #0f3460;
                border-radius: 5px;
            }
            QCheckBox {
                color: #EAEAEA;
            }
            QCheckBox::indicator {
                width: 18px;
                height: 18px;
                border-radius: 4px;
                border: 1px solid #0f3460;
                background-color: #16213e;
            }
            QCheckBox::indicator:checked {
                background-color: #E94560;
            }
            QSplitter::handle {
                background-color: #0f3460;
                width: 3px;
            }
            QScrollBar:vertical {
                background-color: #0a0a15;
                width: 12px;
                border-radius: 6px;
            }
            QScrollBar::handle:vertical {
                background-color: #0f3460;
                border-radius: 6px;
                min-height: 20px;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
            }
        """)
    
    def refresh_serial_ports(self):
        """刷新串口列表"""
        self.serial_port_combo.clear()
        ports = serial.tools.list_ports.comports()
        for port in ports:
            self.serial_port_combo.addItem(f"{port.device} - {port.description}")
        if not ports:
            self.serial_port_combo.addItem("无可用串口")
    
    def apply_config(self):
        """应用配置"""
        conn = self.config.get("connection", {})
        conn_type = conn.get("type", "Serial")
        self.conn_type_combo.setCurrentText(conn_type)
        serial_port = conn.get("serial_port", "COM1")
        if serial_port and self.serial_port_combo.findText(serial_port, Qt.MatchStartsWith) == -1:
            self.serial_port_combo.insertItem(0, serial_port)
        index = self.serial_port_combo.findText(serial_port, Qt.MatchStartsWith)
        if index >= 0:
            self.serial_port_combo.setCurrentIndex(index)
        self.baudrate_combo.setCurrentText(str(conn.get("baudrate", 115200)))
        self.tcp_host_edit.setText(conn.get("tcp_host", "192.168.1.100"))
        self.tcp_port_spin.setValue(conn.get("tcp_port", 8080))
        self.on_conn_type_changed(conn_type)
        
        view = self.config.get("view", {})
        self.gl_view.set_bbox_size(
            view.get("bbox_x", 10.0),
            view.get("bbox_y", 10.0),
            view.get("bbox_z", 10.0)
        )
        self.gl_view.set_trajectory_limit(view.get("trail_length", 100))
    
    def on_conn_type_changed(self, conn_type: str):
        """连接类型改变"""
        if conn_type == "Serial":
            self.serial_port_combo.setEnabled(True)
            self.baudrate_combo.setEnabled(True)
            self.tcp_host_edit.setEnabled(False)
            self.tcp_port_spin.setEnabled(False)
        else:
            self.serial_port_combo.setEnabled(False)
            self.baudrate_combo.setEnabled(False)
            self.tcp_host_edit.setEnabled(True)
            self.tcp_port_spin.setEnabled(True)
    
    def toggle_connection(self):
        """切换连接状态"""
        if self.comm_thread and self.comm_thread.isRunning():
            # 断开连接
            self.comm_thread.disconnect()
            self.comm_thread.quit()
            self.comm_thread.wait()
            self.comm_thread = None
            self.connect_btn.setText("连接")
            self.status_label.setText("状态：已断开")
            self.log_message("已断开连接")
        else:
            # 建立连接
            conn_type = self.conn_type_combo.currentText().lower()
            self.comm_thread = CommunicationThread(conn_type)
            self.comm_thread.data_received.connect(self.on_data_received)
            self.comm_thread.status_update.connect(self.on_status_update)
            self.comm_thread.error_occurred.connect(self.on_error)
            self.comm_thread.connected.connect(self.on_connected)
            
            if conn_type == "serial":
                port_text = self.serial_port_combo.currentText()
                if not port_text or port_text == "无可用串口":
                    self.on_error("没有可用串口，请刷新或在设置中指定串口")
                    self.comm_thread = None
                    return
                port = port_text.split(" - ")[0] if " - " in port_text else port_text
                baudrate = int(self.baudrate_combo.currentText())
                self.comm_thread.setup_serial(port, baudrate)
            else:
                host = self.tcp_host_edit.text()
                port = self.tcp_port_spin.value()
                self.comm_thread.setup_tcp(host, port)

            calib = self.config.get("calibration", {})
            self.comm_thread.setup_calibration(
                calib.get("offset", [0, 0, 0]),
                calib.get("scale", [1, 1, 1])
            )
            
            self.connect_btn.setText("连接中...")
            self.connect_btn.setEnabled(False)
            
            if self.comm_thread.connect():
                self.comm_thread.start()
    
    def on_connected(self, connected: bool):
        """连接状态改变"""
        self.connect_btn.setEnabled(True)
        if connected:
            self.connect_btn.setText("断开")
            self.connect_btn.setStyleSheet("""
                QPushButton {
                    background-color: #E74C3C;
                    color: white;
                    padding: 10px 20px;
                    border-radius: 5px;
                    font-size: 14px;
                    font-weight: bold;
                }
                QPushButton:hover {
                    background-color: #C0392B;
                }
            """)
            self.status_label.setText("状态：已连接")
            self.data_count = 0
            self.start_time = datetime.now()
        else:
            self.connect_btn.setText("连接")
            self.connect_btn.setStyleSheet("""
                QPushButton {
                    background-color: #2ECC71;
                    color: white;
                    padding: 10px 20px;
                    border-radius: 5px;
                    font-size: 14px;
                    font-weight: bold;
                }
                QPushButton:hover {
                    background-color: #27AE60;
                }
                QPushButton:disabled {
                    background-color: #95A5A6;
                }
            """)
    
    def on_status_update(self, message: str):
        """状态更新"""
        self.log_message(message)
    
    def on_error(self, error: str):
        """错误处理"""
        self.log_message(f"错误：{error}", error=True)
        QMessageBox.warning(self, "错误", error)
    
    def on_data_received(self, data: dict):
        """接收数据"""
        self.current_position = data
        self.data_count += 1
        
        # 更新3D视图
        self.gl_view.update_position(
            data.get("x", 0),
            data.get("y", 0),
            data.get("z", 0),
            data.get("status", "")
        )
        
        # 更新标签
        self.x_label.setText(f"X: {data.get('x', 0):.2f}")
        self.y_label.setText(f"Y: {data.get('y', 0):.2f}")
        self.z_label.setText(f"Z: {data.get('z', 0):.2f}")
        self.status_label.setText(f"状态：{data.get('status', 'unknown')}")
        
        # 记录日志（每10条记录一次）
        if self.data_count % 10 == 0:
            self.log_message(f"收到数据 #{self.data_count}: {data}")
    
    def on_position_changed(self, x: float, y: float, z: float):
        """位置改变回调"""
        pass
    
    def update_stats(self):
        """更新统计信息"""
        self.data_count_label.setText(str(self.data_count))
        
        duration = datetime.now() - self.start_time
        hours, remainder = divmod(int(duration.total_seconds()), 3600)
        minutes, seconds = divmod(remainder, 60)
        self.duration_label.setText(f"{hours:02d}:{minutes:02d}:{seconds:02d}")
        
        if duration.total_seconds() > 0:
            rate = self.data_count / duration.total_seconds()
            self.avg_rate_label.setText(f"{rate:.2f} Hz")
    
    def open_settings(self):
        """打开设置对话框"""
        dialog = SettingsDialog(self.config, self)
        if dialog.exec_() == QDialog.Accepted:
            self.config = dialog.get_config()
            self.save_config()
            self.apply_config()
            self.log_message("设置已保存")
    
    def clear_trajectory(self):
        """清除轨迹"""
        self.gl_view.clear_trajectory()
        self.log_message("轨迹已清除")
    
    def export_data(self):
        """导出数据"""
        file_path, _ = QFileDialog.getSaveFileName(
            self, "导出数据", "", "CSV Files (*.csv);;JSON Files (*.json);;All Files (*)"
        )
        if file_path:
            try:
                if file_path.endswith(".json"):
                    with open(file_path, 'w', encoding='utf-8') as f:
                        json.dump({
                            "config": self.config,
                            "last_position": self.current_position,
                            "data_count": self.data_count,
                            "export_time": datetime.now().isoformat()
                        }, f, indent=2, ensure_ascii=False)
                else:
                    with open(file_path, 'w', encoding='utf-8') as f:
                        f.write("Timestamp,X,Y,Z,Status\n")
                        f.write(f"{datetime.now().isoformat()},{self.current_position.get('x', 0):.4f},"
                               f"{self.current_position.get('y', 0):.4f},{self.current_position.get('z', 0):.4f},"
                               f"{self.current_position.get('status', '')}\n")
                self.log_message(f"数据已导出到：{file_path}")
                QMessageBox.information(self, "成功", f"数据已导出到:\n{file_path}")
            except Exception as e:
                self.log_message(f"导出失败：{e}", error=True)
                QMessageBox.critical(self, "错误", f"导出失败:\n{e}")
    
    def log_message(self, message: str, error: bool = False):
        """记录日志"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        color = "#FF6B6B" if error else "#00ff00"
        self.log_text.append(f'<span style="color: {color};">[{timestamp}]</span> {message}')
        
        if self.auto_scroll_check.isChecked():
            self.log_text.verticalScrollBar().setValue(
                self.log_text.verticalScrollBar().maximum()
            )
    
    def load_config(self) -> Dict[str, Any]:
        """加载配置"""
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception as e:
                print(f"加载配置失败：{e}")
        
        # 返回默认配置
        return {
            "connection": {
                "type": "Serial",
                "serial_port": "COM1",
                "baudrate": 115200,
                "tcp_host": "192.168.1.100",
                "tcp_port": 8080
            },
            "view": {
                "bbox_x": 10.0,
                "bbox_y": 10.0,
                "bbox_z": 10.0,
                "trail_length": 100
            },
            "calibration": {
                "offset": [0, 0, 0],
                "scale": [1, 1, 1]
            }
        }
    
    def save_config(self):
        """保存配置"""
        try:
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, indent=2, ensure_ascii=False)
        except Exception as e:
            self.log_message(f"保存配置失败：{e}", error=True)
    
    def closeEvent(self, event):
        """关闭事件"""
        # 保存配置
        self.save_config()
        
        # 断开连接
        if self.comm_thread and self.comm_thread.isRunning():
            self.comm_thread.disconnect()
            self.comm_thread.quit()
            self.comm_thread.wait()
        
        event.accept()


def main():
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    
    # 设置应用程序信息
    app.setApplicationName("硬件电路上位机系统")
    app.setApplicationVersion("1.0.0")
    app.setOrganizationName("IndoorPositioning")
    
    window = MainWindow()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
