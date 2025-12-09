#!/usr/bin/env python
# -*- coding: utf-8 -*-

##########################################################################
# Five Finger Pressure Tracker with Real-time Visualization and CSV Export
#
# This program:
# 1. Detects up to 5 finger contacts on Sensel device
# 2. Maps contacts from left to right to finger positions
# 3. Visualizes pressure in real-time
# 4. Exports data to CSV file
##########################################################################

import sys
sys.path.append('../../sensel-lib-wrappers/sensel-lib-python')
import sensel
import threading
import time
import csv
from datetime import datetime
import matplotlib.pyplot as plt
import matplotlib.animation as animation
from collections import deque
import numpy as np
import matplotlib
matplotlib.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'Arial Unicode MS']
matplotlib.rcParams['axes.unicode_minus'] = False

# Global variables
enter_pressed = False
handle = None
running = True
data_buffer = []
csv_file = None
csv_writer = None

# Finger mapping configuration
finger_names = ["拇指", "食指", "中指", "无名指", "小指"]
finger_names_en = ["Thumb", "Index", "Middle", "Ring", "Pinky"]
active_fingers = []  # Will be set during calibration
num_fingers = 0
is_left_hand = True  # Default to left hand

# Predefined gesture templates
GESTURE_TEMPLATES = {
    '1': {'name': '五指全开', 'fingers': [0, 1, 2, 3, 4], 'desc': '所有五个手指'},
    '2': {'name': '四指(无拇指)', 'fingers': [1, 2, 3, 4], 'desc': '食指、中指、无名指、小指'},
    '3': {'name': '三指(食中无)', 'fingers': [1, 2, 3], 'desc': '食指、中指、无名指'},
    '4': {'name': '捏合(拇食中)', 'fingers': [0, 1, 2], 'desc': '拇指、食指、中指'},
    '5': {'name': '双指(拇食)', 'fingers': [0, 1], 'desc': '拇指、食指'},
    '6': {'name': '双指(食中)', 'fingers': [1, 2], 'desc': '食指、中指'},
    '7': {'name': '单指(食指)', 'fingers': [1], 'desc': '仅食指'},
}

# Data storage for visualization (last 100 samples)
time_window = 100
finger_pressure_history = [deque(maxlen=time_window) for _ in range(5)]
timestamp_history = deque(maxlen=time_window)


def print_banner():
    """Print program banner"""
    print("=" * 60)
    print("  五指压力追踪系统 - Five Finger Pressure Tracker")
    print("=" * 60)
    print("功能:")
    print("  • 实时检测最多5个手指的压力")
    print("  • 动态可视化压力变化")
    print("  • 自动保存数据到CSV文件")
    print("=" * 60)
    print()


def wait_for_enter():
    """Wait for user to press Enter to exit"""
    global enter_pressed, running
    try:
        raw_input("\n按 Enter 键停止采集并保存数据...")
    except NameError:
        input("\n按 Enter 键停止采集并保存数据...")
    enter_pressed = True
    running = False
    return


def open_sensel():
    """Open the first Sensel device found"""
    handle = None
    (error, device_list) = sensel.getDeviceList()
    if device_list.num_devices == 0:
        print("错误: 未找到Sensel设备！")
        return None

    print("找到 {} 个Sensel设备".format(device_list.num_devices))
    (error, handle) = sensel.openDeviceByID(device_list.devices[0].idx)

    if error == 0:
        print("成功打开设备")
    else:
        print("打开设备失败，错误代码: {}".format(error))
        return None

    return handle


def get_sensor_info(handle):
    """Get sensor information"""
    (error, info) = sensel.getSensorInfo(handle)
    if error == 0:
        print("\n传感器信息:")
        print("  尺寸: {:.1f} x {:.1f} mm".format(info.width, info.height))
        print("  分辨率: {} x {} 像素".format(info.num_cols, info.num_rows))
        print("  最大触点数: {}".format(info.max_contacts))
    return info


def select_hand():
    """Ask user to select left or right hand"""
    global is_left_hand

    print("\n" + "=" * 60)
    print("  步骤 1: 选择手型")
    print("=" * 60)
    print("\n请选择您使用的是左手还是右手:")
    print("  [L] 左手 (Left Hand)  - 从左到右: 小指 → 拇指")
    print("  [R] 右手 (Right Hand) - 从左到右: 拇指 → 小指")

    while True:
        try:
            choice = raw_input("\n请输入 L 或 R [默认: L]: ").strip().upper()
        except NameError:
            choice = input("\n请输入 L 或 R [默认: L]: ").strip().upper()

        if choice == '' or choice == 'L':
            is_left_hand = True
            print("✓ 已选择: 左手")
            break
        elif choice == 'R':
            is_left_hand = False
            print("✓ 已选择: 右手")
            break
        else:
            print("✗ 无效输入，请输入 L 或 R")


def select_gesture_template():
    """Let user select a predefined gesture template"""
    global active_fingers, num_fingers

    print("\n" + "=" * 60)
    print("  步骤 2: 选择手势模板")
    print("=" * 60)
    print("\n预设手势模板:")
    print("-" * 60)

    for key in sorted(GESTURE_TEMPLATES.keys()):
        template = GESTURE_TEMPLATES[key]
        print("  [{}] {} - {}".format(key, template['name'], template['desc']))

    print("  [0] 自定义 - 手动检测并配置")
    print("-" * 60)

    while True:
        try:
            choice = raw_input("\n请选择手势模板 [1-7 或 0 自定义]: ").strip()
        except NameError:
            choice = input("\n请选择手势模板 [1-7 或 0 自定义]: ").strip()

        if choice in GESTURE_TEMPLATES:
            template = GESTURE_TEMPLATES[choice]
            finger_indices = template['fingers']

            # Map finger indices to names based on hand type
            if is_left_hand:
                # Left hand: reverse order (pinky to thumb)
                active_fingers = [finger_names[4 - i] for i in finger_indices]
            else:
                # Right hand: normal order (thumb to pinky)
                active_fingers = [finger_names[i] for i in finger_indices]

            num_fingers = len(active_fingers)

            print("\n✓ 已选择模板: {}".format(template['name']))
            print("\n手指配置 ({})：".format("左手" if is_left_hand else "右手"))
            for i, finger in enumerate(active_fingers):
                print("  位置 {} (从左到右): {}".format(i+1, finger))

            return 'template', None
        elif choice == '0':
            print("\n✓ 已选择: 自定义模式")
            return 'custom', None
        else:
            print("✗ 无效输入，请输入 0-7")


def calibrate_fingers(handle):
    """
    Calibration phase: Ask user to place fingers and identify which ones are active
    """
    global active_fingers, num_fingers

    print("\n" + "=" * 60)
    print("  步骤 3: 手指校准与检测")
    print("=" * 60)

    # Set frame content to contacts
    error = sensel.setFrameContent(handle, sensel.FRAME_CONTENT_CONTACTS_MASK)
    (error, frame) = sensel.allocateFrameData(handle)
    error = sensel.startScanning(handle)
    if error != 0:
        print("启动扫描失败，错误代码: {}".format(error))
        sensel.freeFrameData(handle, frame)
        sensel.close(handle)
        sys.exit(1)

    print("\n请将您配置的手指放在传感器上...")
    print("从左到右依次放置")
    print("\n将在 15 秒后自动开始检测，请保持手指稳定...")

    # 倒计时 15 秒后自动开始，无需按键
    for i in range(15, 0, -1):
        sys.stdout.write("\r倒计时 {} 秒...".format(i))
        sys.stdout.flush()
        time.sleep(1)
    print("\r开始检测...      ")

    print("\n正在检测触点...")
    print("请保持手指稳定，检测中... (5秒)")

    # Read sensor to get contacts with longer detection time and error handling
    contacts = []
    error_count = 0
    success_count = 0

    for i in range(50):  # Longer detection period (5 seconds)
        error = sensel.readSensor(handle)

        if error != 0:
            error_count += 1
            if error_count <= 3:
                print("  读取错误 #{} (将重试)".format(error_count))
            else:
                print("  连续读取失败，尝试重新初始化扫描...")
                sensel.stopScanning(handle)
                sensel.freeFrameData(handle, frame)
                # 重新配置为触点模式并分配新帧，避免设备状态异常
                sensel.setFrameContent(handle, sensel.FRAME_CONTENT_CONTACTS_MASK)
                (error, frame) = sensel.allocateFrameData(handle)
                error = sensel.startScanning(handle)
                if error != 0:
                    print("  重新启动扫描失败，错误代码: {}".format(error))
                    break
            time.sleep(0.1)
            continue

        (error, num_frames) = sensel.getNumAvailableFrames(handle)

        if error != 0:
            error_count += 1
            time.sleep(0.1)
            continue

        success_count += 1

        for j in range(num_frames):
            error = sensel.getFrame(handle, frame)

            if error != 0:
                error_count += 1
                continue

            if frame.n_contacts > 0:
                frame_contacts = []
                for n in range(frame.n_contacts):
                    c = frame.contacts[n]
                    frame_contacts.append({'x': c.x_pos, 'y': c.y_pos, 'force': c.total_force})
                contacts.append(frame_contacts)

        time.sleep(0.1)

    print("  检测完成: 成功读取 {} 次, 错误 {} 次".format(success_count, error_count))

    # Stop scanning temporarily
    error = sensel.stopScanning(handle)

    # Check if error rate is too high
    if error_count > 30:
        print("\n⚠ 警告: 通信错误率过高 ({}/50)".format(error_count))
        print("  可能的问题:")
        print("    - USB连接不稳定")
        print("    - 设备被其他程序干扰")
        print("    - USB口供电不足")
        print("\n  建议:")
        print("    [1] 继续使用当前数据")
        print("    [2] 重新检测")
        print("    [3] 退出程序，检查USB连接")

        while True:
            try:
                choice = raw_input("\n请选择 [1/2/3]: ").strip()
            except NameError:
                choice = input("\n请选择 [1/2/3]: ").strip()

            if choice == '1':
                print("继续使用当前数据...")
                break
            elif choice == '2':
                return calibrate_fingers(handle)
            elif choice == '3':
                print("退出程序")
                sensel.freeFrameData(handle, frame)
                sensel.close(handle)
                sys.exit(0)
            else:
                print("✗ 无效输入")

    if not contacts:
        print("\n警告: 未检测到触点！")
        print("将使用预设配置继续运行...")
        if not active_fingers:
            active_fingers = finger_names[:num_fingers] if num_fingers > 0 else finger_names
            num_fingers = len(active_fingers)
    else:
        # Get the most recent contact frame with maximum contacts
        max_contacts_frame = max(contacts, key=lambda x: len(x))
        detected_num = len(max_contacts_frame)

        print("\n✓ 检测到 {} 个触点".format(detected_num))

        # Sort contacts by x position (left to right)
        sorted_contacts = sorted(max_contacts_frame, key=lambda x: x['x'])

        # Display detected positions
        print("\n从左到右的触点位置:")
        for i, contact in enumerate(sorted_contacts):
            print("  位置 {}: X={:.1f}mm, Y={:.1f}mm, 压力={:.2f}g".format(
                i+1, contact['x'], contact['y'], contact['force']))

        # Verify detected number matches expected
        if detected_num != num_fingers:
            print("\n⚠ 警告: 检测到的触点数 ({}) 与预期手指数 ({}) 不匹配".format(detected_num, num_fingers))
            print("  选项:")
            print("    [1] 使用检测到的触点数 ({})".format(detected_num))
            print("    [2] 保持预设配置 ({})".format(num_fingers))
            print("    [3] 重新检测")

            while True:
                try:
                    choice = raw_input("\n请选择 [1/2/3]: ").strip()
                except NameError:
                    choice = input("\n请选择 [1/2/3]: ").strip()

                if choice == '1':
                    # Adjust active_fingers based on detected number
                    if detected_num < num_fingers:
                        active_fingers = active_fingers[:detected_num]
                    elif detected_num > num_fingers:
                        # Add more fingers if needed
                        remaining = [f for f in finger_names if f not in active_fingers]
                        active_fingers.extend(remaining[:detected_num - num_fingers])
                    num_fingers = detected_num
                    break
                elif choice == '2':
                    print("保持预设配置")
                    break
                elif choice == '3':
                    return calibrate_fingers(handle)  # Recursive call to retry
                else:
                    print("✗ 无效输入")

    print("\n" + "=" * 60)
    print("  手指映射最终确认")
    print("=" * 60)
    print("\n手型: {}".format("左手" if is_left_hand else "右手"))
    print("手指配置 (从左到右):")
    for i, finger in enumerate(active_fingers):
        print("  位置 {}: {}".format(i+1, finger))
    print("\n确认后将开始数据采集...")

    try:
        raw_input("按 Enter 确认并开始...")
    except NameError:
        input("按 Enter 确认并开始...")

    print("\n✓ 校准完成！开始数据采集...\n")

    # Restart scanning
    # Reconfigure contacts frame after stopScanning so resumed scan returns contact data
    error = sensel.setFrameContent(handle, sensel.FRAME_CONTENT_CONTACTS_MASK)
    (error, frame) = sensel.allocateFrameData(handle)
    error = sensel.startScanning(handle)

    return frame


def init_csv_file():
    """Initialize CSV file for data export"""
    global csv_file, csv_writer

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = "finger_pressure_data_{}.csv".format(timestamp)

    csv_file = open(filename, 'w', newline='')
    csv_writer = csv.writer(csv_file)

    # Write header
    header = ['Timestamp', 'Time(s)']
    for finger in active_fingers:
        header.append('{}_Force(g)'.format(finger))
    header.append('Total_Force(g)')

    csv_writer.writerow(header)

    print("CSV文件已创建: {}".format(filename))
    return filename


def map_contacts_to_fingers(contacts):
    """
    Map detected contacts to fingers based on x position (left to right)
    Returns: dict with finger names as keys and force values
    """
    finger_forces = {finger: 0.0 for finger in active_fingers}

    if not contacts:
        return finger_forces

    # Sort contacts by x position (left to right)
    sorted_contacts = sorted(contacts, key=lambda c: c.x_pos)

    # Map to active fingers (up to num_fingers)
    for i, contact in enumerate(sorted_contacts[:num_fingers]):
        if i < len(active_fingers):
            finger_forces[active_fingers[i]] = contact.total_force

    return finger_forces


def scan_frames(frame, info, start_time):
    """Scan frames and collect data"""
    global data_buffer, csv_writer

    error = sensel.readSensor(handle)
    (error, num_frames) = sensel.getNumAvailableFrames(handle)

    for i in range(num_frames):
        error = sensel.getFrame(handle, frame)

        # Get current timestamp
        current_time = time.time() - start_time
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]

        # Extract contacts
        contacts = []
        if frame.n_contacts > 0:
            for n in range(frame.n_contacts):
                contacts.append(frame.contacts[n])

        # Map contacts to fingers
        finger_forces = map_contacts_to_fingers(contacts)

        # Calculate total force
        total_force = sum(finger_forces.values())

        # Store data
        data_point = {
            'timestamp': timestamp,
            'time': current_time,
            'forces': finger_forces.copy(),
            'total': total_force
        }
        data_buffer.append(data_point)

        # Update visualization data
        timestamp_history.append(current_time)
        for i, finger in enumerate(finger_names):
            if finger in active_fingers:
                finger_pressure_history[i].append(finger_forces[finger])
            else:
                finger_pressure_history[i].append(0.0)

        # Write to CSV
        if csv_writer:
            row = [timestamp, "{:.3f}".format(current_time)]
            for finger in active_fingers:
                row.append("{:.2f}".format(finger_forces[finger]))
            row.append("{:.2f}".format(total_force))
            csv_writer.writerow(row)

        # Print to console (throttled)
        if len(data_buffer) % 10 == 0:
            force_str = ", ".join(["{}: {:.1f}g".format(f, finger_forces[f]) for f in active_fingers])
            print("时间: {:.2f}s | {} | 总计: {:.1f}g".format(current_time, force_str, total_force))


def close_sensel(frame):
    """Close Sensel device and cleanup"""
    global csv_file

    if handle:
        error = sensel.freeFrameData(handle, frame)
        error = sensel.stopScanning(handle)
        error = sensel.close(handle)

    if csv_file:
        csv_file.close()

    print("\n设备已关闭")


def setup_visualization():
    """Setup matplotlib visualization"""
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 8))

    # Plot 1: Real-time line chart for each finger
    lines = []
    colors = ['#FF6B6B', '#4ECDC4', '#45B7D1', '#FFA07A', '#98D8C8']
    for i, finger in enumerate(finger_names):
        if finger in active_fingers:
            line, = ax1.plot([], [], label=finger, linewidth=2, color=colors[i])
            lines.append(line)

    ax1.set_xlim(0, 10)
    ax1.set_ylim(0, 1000)
    ax1.set_xlabel('时间 (秒)', fontsize=12)
    ax1.set_ylabel('压力 (克)', fontsize=12)
    ax1.set_title('五指压力实时监测', fontsize=14, fontweight='bold')
    ax1.legend(loc='upper right')
    ax1.grid(True, alpha=0.3)

    # Plot 2: Bar chart for current pressure
    bar_positions = np.arange(len(active_fingers))
    bars = ax2.bar(bar_positions, [0] * len(active_fingers), color=[colors[finger_names.index(f)] for f in active_fingers])
    ax2.set_xlabel('手指', fontsize=12)
    ax2.set_ylabel('当前压力 (克)', fontsize=12)
    ax2.set_title('当前压力分布', fontsize=14, fontweight='bold')
    ax2.set_xticks(bar_positions)
    ax2.set_xticklabels(active_fingers)
    ax2.set_ylim(0, 1000)
    ax2.grid(True, alpha=0.3, axis='y')

    plt.tight_layout()

    return fig, ax1, ax2, lines, bars


def animate(frame_num, ax1, ax2, lines, bars):
    """Animation update function"""
    if not running:
        return lines + list(bars)

    # Update line chart
    if len(timestamp_history) > 0:
        time_data = list(timestamp_history)

        # Auto-scale x-axis
        if time_data[-1] > 10:
            ax1.set_xlim(max(0, time_data[-1] - 10), time_data[-1])

        line_idx = 0
        for i, finger in enumerate(finger_names):
            if finger in active_fingers:
                pressure_data = list(finger_pressure_history[i])
                lines[line_idx].set_data(time_data, pressure_data)
                line_idx += 1

        # Auto-scale y-axis
        max_pressure = max([max(finger_pressure_history[i]) if len(finger_pressure_history[i]) > 0 else 0
                           for i in range(5)])
        if max_pressure > 0:
            ax1.set_ylim(0, max(1000, max_pressure * 1.2))

    # Update bar chart
    if len(data_buffer) > 0:
        latest_data = data_buffer[-1]
        for i, finger in enumerate(active_fingers):
            bars[i].set_height(latest_data['forces'][finger])

        # Auto-scale bar chart y-axis
        max_bar_height = max([latest_data['forces'][f] for f in active_fingers])
        if max_bar_height > 0:
            ax2.set_ylim(0, max(1000, max_bar_height * 1.2))

    return lines + list(bars)


def main():
    """Main function"""
    global handle, running

    print_banner()

    # Open device
    handle = open_sensel()
    if handle is None:
        return

    # Get sensor info
    info = get_sensor_info(handle)

    # Step 1: Select hand type
    select_hand()

    # Step 2: Select gesture template
    mode, _ = select_gesture_template()

    # Step 3: Calibrate fingers (detect contacts)
    frame = calibrate_fingers(handle)

    if num_fingers == 0:
        print("错误: 未检测到手指")
        close_sensel(frame)
        return

    # Initialize CSV file
    csv_filename = init_csv_file()

    # Start data collection thread
    start_time = time.time()

    # Setup visualization
    fig, ax1, ax2, lines, bars = setup_visualization()

    # Create animation
    ani = animation.FuncAnimation(
        fig,
        animate,
        fargs=(ax1, ax2, lines, bars),
        interval=50,  # Update every 50ms (20 FPS)
        blit=True
    )

    # Start input thread
    input_thread = threading.Thread(target=wait_for_enter)
    input_thread.daemon = True
    input_thread.start()

    # Start data collection in separate thread
    def data_collection_loop():
        while running and not enter_pressed:
            scan_frames(frame, info, start_time)
            time.sleep(0.01)  # 100Hz sampling rate

    collection_thread = threading.Thread(target=data_collection_loop)
    collection_thread.daemon = True
    collection_thread.start()

    # Show plot (blocking)
    plt.show()

    # Cleanup
    running = False
    time.sleep(0.5)  # Wait for threads to finish
    close_sensel(frame)

    print("\n" + "=" * 60)
    print("数据采集完成!")
    print("  总采样数: {}".format(len(data_buffer)))
    print("  数据文件: {}".format(csv_filename))
    print("=" * 60)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n程序被用户中断")
        running = False
        if handle:
            sensel.stopScanning(handle)
            sensel.close(handle)
        if csv_file:
            csv_file.close()
    except Exception as e:
        print("\n错误: {}".format(e))
        import traceback
        traceback.print_exc()
        running = False
        if handle:
            try:
                sensel.stopScanning(handle)
                sensel.close(handle)
            except:
                pass
        if csv_file:
            csv_file.close()
