#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Sensel 设备诊断工具
用于测试设备连接和读取是否正常
"""

import sys
sys.path.append('../../sensel-lib-wrappers/sensel-lib-python')
import sensel
import time

print("=" * 60)
print("  Sensel 设备诊断工具")
print("=" * 60)

# Step 1: 检测设备
print("\n[步骤 1] 检测设备...")
(error, device_list) = sensel.getDeviceList()

if error != 0:
    print("错误: getDeviceList 返回错误码 {}".format(error))
    sys.exit(1)

print("发现 {} 个设备".format(device_list.num_devices))

if device_list.num_devices == 0:
    print("\n❌ 未找到Sensel设备！")
    print("\n请检查:")
    print("  1. USB连接是否正常")
    print("  2. 驱动是否已安装")
    print("  3. 设备是否被其他程序占用")
    sys.exit(1)

for i in range(device_list.num_devices):
    device = device_list.devices[i]
    print("  设备 {}: ID={}, 串口={}".format(i, device.idx, device.serial_num))

# Step 2: 打开设备
print("\n[步骤 2] 打开设备...")
(error, handle) = sensel.openDeviceByID(device_list.devices[0].idx)

if error != 0:
    print("❌ 打开设备失败，错误码: {}".format(error))
    sys.exit(1)

print("✓ 设备打开成功")

# Step 3: 获取传感器信息
print("\n[步骤 3] 获取传感器信息...")
(error, info) = sensel.getSensorInfo(handle)

if error != 0:
    print("❌ 获取信息失败，错误码: {}".format(error))
    sensel.close(handle)
    sys.exit(1)

print("✓ 传感器信息:")
print("  尺寸: {:.1f} x {:.1f} mm".format(info.width, info.height))
print("  分辨率: {} x {} 像素".format(info.num_cols, info.num_rows))
print("  最大触点数: {}".format(info.max_contacts))

# Step 4: 配置帧内容
print("\n[步骤 4] 配置帧内容...")
error = sensel.setFrameContent(handle, sensel.FRAME_CONTENT_CONTACTS_MASK)

if error != 0:
    print("❌ 配置失败，错误码: {}".format(error))
    sensel.close(handle)
    sys.exit(1)

print("✓ 帧内容配置成功")

# Step 5: 分配帧数据
print("\n[步骤 5] 分配帧数据...")
(error, frame) = sensel.allocateFrameData(handle)

if error != 0:
    print("❌ 分配失败，错误码: {}".format(error))
    sensel.close(handle)
    sys.exit(1)

print("✓ 帧数据分配成功")

# Step 6: 开始扫描
print("\n[步骤 6] 开始扫描...")
error = sensel.startScanning(handle)

if error != 0:
    print("❌ 启动扫描失败，错误码: {}".format(error))
    sensel.freeFrameData(handle, frame)
    sensel.close(handle)
    sys.exit(1)

print("✓ 扫描已启动")

# Step 7: 测试读取
print("\n[步骤 7] 测试数据读取...")
print("请在传感器上放置手指...")
print("测试 10 秒...\n")

success_count = 0
error_count = 0
contact_detected = False

for i in range(100):  # 10 seconds
    error = sensel.readSensor(handle)

    if error != 0:
        error_count += 1
        if error_count <= 3:
            print("⚠ 读取错误 #{}: 错误码 {}".format(error_count, error))
        continue

    (error, num_frames) = sensel.getNumAvailableFrames(handle)

    if error != 0:
        error_count += 1
        continue

    success_count += 1

    for j in range(num_frames):
        error = sensel.getFrame(handle, frame)

        if error != 0:
            error_count += 1
            continue

        if frame.n_contacts > 0:
            if not contact_detected:
                contact_detected = True
                print("\n✓ 检测到触点！")

            print("  帧 {}: {} 个触点".format(i, frame.n_contacts), end='')
            for n in range(min(frame.n_contacts, 5)):
                c = frame.contacts[n]
                print(" | 触点{}: X={:.1f}, Y={:.1f}, F={:.1f}g".format(
                    n+1, c.x_pos, c.y_pos, c.total_force), end='')
            print()

    time.sleep(0.1)

# Step 8: 清理
print("\n[步骤 8] 清理资源...")
sensel.stopScanning(handle)
sensel.freeFrameData(handle, frame)
sensel.close(handle)

print("\n" + "=" * 60)
print("  诊断结果")
print("=" * 60)
print("成功读取次数: {}".format(success_count))
print("错误次数: {}".format(error_count))
print("是否检测到触点: {}".format("是" if contact_detected else "否"))

if error_count > 50:
    print("\n❌ 设备通信错误率过高！")
    print("\n可能的问题:")
    print("  1. USB连接不稳定，尝试更换USB口")
    print("  2. USB线缆质量不佳")
    print("  3. 设备固件需要更新")
    print("  4. 驱动版本不匹配")
    print("\n建议:")
    print("  • 尝试使用USB 2.0接口")
    print("  • 关闭其他占用USB带宽的设备")
    print("  • 在Sensel App中更新固件")
elif not contact_detected and error_count < 10:
    print("\n⚠ 设备通信正常，但未检测到触点")
    print("\n可能的原因:")
    print("  1. 未在传感器上放置手指")
    print("  2. 压力过小（需要 > 5g）")
    print("  3. 传感器需要校准")
    print("\n建议:")
    print("  • 在Sensel App中校准传感器")
    print("  • 增加按压力度")
elif contact_detected and error_count < 10:
    print("\n✓ 设备工作正常！")
else:
    print("\n⚠ 设备工作但偶尔出现通信错误")
    print("建议检查USB连接")

print("=" * 60)
