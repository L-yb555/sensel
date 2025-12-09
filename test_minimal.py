#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Minimal Test Program - Only test device connection
"""

import sys
sys.path.append('../../sensel-lib-wrappers/sensel-lib-python')
import sensel
import time

print("Connecting to device...")

# Get device list
(error, device_list) = sensel.getDeviceList()

if device_list.num_devices == 0:
    print("No device found!")
    print("\nPlease check:")
    print("1. Device is connected")
    print("2. Sensel App is closed")
    print("3. Run as administrator")
    sys.exit(1)

print("Found {} device(s)".format(device_list.num_devices))

# Open device
(error, handle) = sensel.openDeviceByID(device_list.devices[0].idx)

if error != 0:
    print("Failed to open device, error code: {}".format(error))
    print("\nPossible causes:")
    print("1. Device occupied by other program - Close Sensel App")
    print("2. Insufficient permissions - Run as administrator")
    print("3. USB connection issue - Try reconnecting")
    sys.exit(1)

print("Device opened successfully!")

# Get info
(error, info) = sensel.getSensorInfo(handle)
print("Sensor size: {:.1f} x {:.1f} mm".format(info.width, info.height))

# Configure and start
sensel.setFrameContent(handle, sensel.FRAME_CONTENT_CONTACTS_MASK)
(error, frame) = sensel.allocateFrameData(handle)
sensel.startScanning(handle)

print("\nPlease touch the sensor...")
print("Testing for 5 seconds...")

detected = False
error_count = 0

for i in range(50):
    error = sensel.readSensor(handle)
    if error != 0:
        error_count += 1
        if error_count <= 3:
            print("Read error #{}: code {}".format(error_count, error))
        continue

    (error, num_frames) = sensel.getNumAvailableFrames(handle)
    if error != 0:
        error_count += 1
        continue

    for j in range(num_frames):
        error = sensel.getFrame(handle, frame)
        if error != 0:
            error_count += 1
            continue

        if frame.n_contacts > 0:
            if not detected:
                print("\nSuccessfully detected contacts! Device is working!")
                detected = True
            print("Contacts: {} | ".format(frame.n_contacts), end='')
            for n in range(min(frame.n_contacts, 3)):
                c = frame.contacts[n]
                print("C{}: X={:.1f} Y={:.1f} F={:.1f}g | ".format(
                    n+1, c.x_pos, c.y_pos, c.total_force), end='')
            print()

    time.sleep(0.1)

print("\n" + "=" * 60)
print("Test Results:")
print("  Errors: {}".format(error_count))
print("  Contacts detected: {}".format("Yes" if detected else "No"))
print("=" * 60)

if error_count > 25:
    print("\nDevice communication error rate too high!")
    print("Try:")
    print("  1. Use different USB port")
    print("  2. Check USB cable quality")
    print("  3. Update firmware in Sensel App")
elif not detected and error_count < 10:
    print("\nDevice communication OK, but no contacts detected")
    print("Make sure to press firmly on the sensor surface")
elif detected and error_count < 10:
    print("\nDevice is working perfectly!")

# Cleanup
sensel.stopScanning(handle)
sensel.freeFrameData(handle, frame)
sensel.close(handle)

print("\nTest completed!")
