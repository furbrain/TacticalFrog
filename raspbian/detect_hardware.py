import os
import subprocess
import sys
import time
import smbus2

BUSSES=[0, 10]
RESULT_FILE = "/run/hardware.env"
 
# Order matters: first address that ACKs wins.
MODELS = (("B0444", 0x0C, "arducam-pivariety"), ("B0568", 0x1A, "imx335"))

def sh(*args):
    return subprocess.run(args, capture_output=True, text=True)

sh("pinctrl", "34", "op", "dh") # turn on power_enable for CAM0
time.sleep(0.1)


def fail(msg):
    print(msg)
    with open(RESULT_FILE, "w") as f:
        f.write("FOUND_CAM=ERROR\n")
    sys.exit(1)

found = []
for bus in BUSSES:
    with smbus2.SMBus(bus) as i2c:
        for id, address, overlay in MODELS:
            try:
                i2c.write_quick(address)
                print(f"Detected {overlay} on bus {bus} at address {hex(address)}")
                found.append((id, overlay))
            except Exception as e:
                print(f"No camera detected on bus {bus} at address {hex(address)}: {e}")

if len(found) < 2:
    fail("Not enough cameras detected")
if found[0][0] != found[1][0]:
    fail("Cameras are not the same model")

#install the driver
sh("dtoverlay", f"{found[0][1]}")
sh("dtoverlay", f"{found[0][1]},cam0")

#confirm success
with open(RESULT_FILE, "w") as f:
    f.write(f"FOUND_CAM={found[0][0]}\n")

