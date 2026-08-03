#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
模拟下位机数据发送器 - 用于测试上位机系统
Simulated Lower Computer Data Sender - For Testing Upper Computer System
"""

import serial
import socket
import time
import json
import random
import threading


class SerialSimulator:
    """串口数据模拟器"""
    
    def __init__(self, port="COM1", baudrate=115200):
        self.port = port
        self.baudrate = baudrate
        self.running = False
        
    def send_json_data(self):
        """发送 JSON 格式数据"""
        try:
            ser = serial.Serial(self.port, self.baudrate, timeout=1)
            print(f"已打开串口：{self.port} @ {self.baudrate}")
            self.running = True
            
            x, y, z = 0.0, 0.0, 0.0
            while self.running:
                # 模拟随机移动
                x += random.uniform(-0.5, 0.5)
                y += random.uniform(-0.5, 0.5)
                z += random.uniform(-0.2, 0.2)
                
                # 限制范围
                x = max(-5, min(5, x))
                y = max(-5, min(5, y))
                z = max(-2, min(2, z))
                
                data = {
                    "x": round(x, 4),
                    "y": round(y, 4),
                    "z": round(z, 4),
                    "status": "ok",
                    "timestamp": time.time()
                }
                
                ser.write(json.dumps(data).encode('utf-8') + b'\n')
                print(f"发送：{data}")
                time.sleep(0.1)
                
        except Exception as e:
            print(f"错误：{e}")
        finally:
            if 'ser' in locals():
                ser.close()
    
    def send_csv_data(self):
        """发送 CSV 格式数据"""
        try:
            ser = serial.Serial(self.port, self.baudrate, timeout=1)
            print(f"已打开串口：{self.port} @ {self.baudrate}")
            self.running = True
            
            x, y, z = 0.0, 0.0, 0.0
            while self.running:
                x += random.uniform(-0.5, 0.5)
                y += random.uniform(-0.5, 0.5)
                z += random.uniform(-0.2, 0.2)
                
                x = max(-5, min(5, x))
                y = max(-5, min(5, y))
                z = max(-2, min(2, z))
                
                csv_line = f"{x:.4f},{y:.4f},{z:.4f},ok\n"
                ser.write(csv_line.encode('utf-8'))
                print(f"发送：{csv_line.strip()}")
                time.sleep(0.1)
                
        except Exception as e:
            print(f"错误：{e}")
        finally:
            if 'ser' in locals():
                ser.close()
    
    def stop(self):
        self.running = False


class TCPSimulator:
    """TCP 数据模拟器"""
    
    def __init__(self, host="127.0.0.1", port=8080):
        self.host = host
        self.port = port
        self.running = False
        self.server_socket = None
        self.client_socket = None
        
    def start_server(self, format_type="json"):
        """启动 TCP 服务器并发送数据"""
        try:
            self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.server_socket.bind((self.host, self.port))
            self.server_socket.listen(1)
            print(f"TCP 服务器已启动：{self.host}:{self.port}")
            print("等待客户端连接...")
            
            self.client_socket, addr = self.server_socket.accept()
            print(f"客户端已连接：{addr}")
            self.running = True
            
            x, y, z = 0.0, 0.0, 0.0
            while self.running:
                x += random.uniform(-0.5, 0.5)
                y += random.uniform(-0.5, 0.5)
                z += random.uniform(-0.2, 0.2)
                
                x = max(-5, min(5, x))
                y = max(-5, min(5, y))
                z = max(-2, min(2, z))
                
                if format_type == "json":
                    data = {
                        "x": round(x, 4),
                        "y": round(y, 4),
                        "z": round(z, 4),
                        "status": "ok",
                        "timestamp": time.time()
                    }
                    message = json.dumps(data) + '\n'
                else:
                    message = f"{x:.4f},{y:.4f},{z:.4f},ok\n"
                
                self.client_socket.sendall(message.encode('utf-8'))
                print(f"发送：{message.strip()}")
                time.sleep(0.1)
                
        except Exception as e:
            print(f"错误：{e}")
        finally:
            self.stop()
    
    def stop(self):
        self.running = False
        if self.client_socket:
            self.client_socket.close()
        if self.server_socket:
            self.server_socket.close()
        print("TCP 服务器已停止")


def main():
    print("=" * 60)
    print("硬件电路上位机系统 - 数据模拟器")
    print("=" * 60)
    print("\n请选择模拟模式:")
    print("1. 串口 JSON 格式")
    print("2. 串口 CSV 格式")
    print("3. TCP JSON 格式")
    print("4. TCP CSV 格式")
    print("\n注意：使用虚拟串口前需要先创建虚拟串口对")
    print("Linux: socat -d -d pty,raw,echo=0 pty,raw,echo=0")
    print("Windows: 使用 com0com 或其他虚拟串口软件")
    print("=" * 60)
    
    choice = input("\n请输入选择 (1-4): ").strip()
    
    if choice == "1":
        port = input("请输入串口号 [COM1]: ").strip() or "COM1"
        baudrate = int(input("请输入波特率 [115200]: ").strip() or "115200")
        simulator = SerialSimulator(port, baudrate)
        print("\n开始发送 JSON 格式数据...")
        print("按 Ctrl+C 停止")
        try:
            simulator.send_json_data()
        except KeyboardInterrupt:
            simulator.stop()
            print("\n已停止")
    
    elif choice == "2":
        port = input("请输入串口号 [COM1]: ").strip() or "COM1"
        baudrate = int(input("请输入波特率 [115200]: ").strip() or "115200")
        simulator = SerialSimulator(port, baudrate)
        print("\n开始发送 CSV 格式数据...")
        print("按 Ctrl+C 停止")
        try:
            simulator.send_csv_data()
        except KeyboardInterrupt:
            simulator.stop()
            print("\n已停止")
    
    elif choice == "3":
        host = input("请输入主机地址 [127.0.0.1]: ").strip() or "127.0.0.1"
        port = int(input("请输入端口号 [8080]: ").strip() or "8080")
        simulator = TCPSimulator(host, port)
        print("\n启动 TCP 服务器（JSON 格式）...")
        print("按 Ctrl+C 停止")
        try:
            simulator.start_server("json")
        except KeyboardInterrupt:
            simulator.stop()
    
    elif choice == "4":
        host = input("请输入主机地址 [127.0.0.1]: ").strip() or "127.0.0.1"
        port = int(input("请输入端口号 [8080]: ").strip() or "8080")
        simulator = TCPSimulator(host, port)
        print("\n启动 TCP 服务器（CSV 格式）...")
        print("按 Ctrl+C 停止")
        try:
            simulator.start_server("csv")
        except KeyboardInterrupt:
            simulator.stop()
    
    else:
        print("无效的选择！")


if __name__ == "__main__":
    main()
