#!/usr/bin/python3
# IC-7300 Date & Time Sync Script - Clean CI-V BCD Implementation
import time
import serial
import os
import sys

gmtoffset = -3  # Change to match your local GMT offset
serialport = "/dev/ttyUSB0"
baudrate = 9600

# Helper function: Convert decimal to BCD byte (e.g., 26 -> 0x26)
def dec2bcd(val):
    return ((val // 10) << 4) | (val % 10)

if not os.path.exists(serialport):
    print(f"Error: {serialport} not found.")
    sys.exit(1)

# Wait for top of minute to sync cleanly
seconds = int(time.strftime("%S"))
while seconds != 0:
    time.sleep(0.05)
    seconds = int(time.strftime("%S"))

# Calculate target date and time (accounting for GMT offset)
now = time.time()
target_time = time.localtime(now + 60 + (gmtoffset * 3600))

# Extract Date components (IC-7300 expects Year as 2 digits, Month, Day)
year = target_time.tm_year % 100
month = target_time.tm_mon
day = target_time.tm_mday

# Extract Time components
hours = target_time.tm_hour
minutes = target_time.tm_min

# Build CI-V Packet for DATE:
# Preamble: FE FE 94 E0 1A 05 00 94 [YYYY_BCD] [MM_BCD] [DD_BCD] FD
# Note: Year is 2 bytes in BCD (e.g., 2026 -> 0x20 0x26)
year_century_bcd = dec2bcd(target_time.tm_year // 100)
year_bcd = dec2bcd(year)
month_bcd = dec2bcd(month)
day_bcd = dec2bcd(day)

date_packet = bytes([
    0xFE, 0xFE,       # CI-V Preamble
    0x94,             # IC-7300 CI-V Address
    0xE0,             # Controller (PC) Address
    0x1A, 0x05, 0x00, # Command: Date setting
    0x94,             # Sub-command: Date mode
    year_century_bcd, # Century (0x20)
    year_bcd,         # Year (0x26)
    month_bcd,        # Month
    day_bcd,          # Day
    0xFD              # End of Packet
])

# Build CI-V Packet for TIME:
# Preamble: FE FE 94 E0 1A 05 00 95 [HH_BCD] [MM_BCD] FD
time_packet = bytes([
    0xFE, 0xFE,
    0x94,
    0xE0,
    0x1A, 0x05, 0x00,
    0x95,             # Sub-command: Time mode
    dec2bcd(hours),   # Hour
    dec2bcd(minutes), # Minute
    0xFD
])

ser = None
try:
    ser = serial.Serial(serialport, baudrate, timeout=1, exclusive=False)
    
    # Flush input buffer
    ser.reset_input_buffer()
    
    # 1. Send Date Packet
    ser.write(date_packet)
    ser.flush()
    time.sleep(0.1)
    if ser.in_waiting:
        ser.read(ser.in_waiting)  # Consume ACK/Echo bytes

    # 2. Send Time Packet
    ser.write(time_packet)
    ser.flush()
    time.sleep(0.1)
    if ser.in_waiting:
        ser.read(ser.in_waiting)  # Consume ACK/Echo bytes

finally:
    if ser and ser.is_open:
        ser.close()
        del ser

# Cushion delay so Linux releases the TTY node before WSJT-X starts
time.sleep(0.5)
