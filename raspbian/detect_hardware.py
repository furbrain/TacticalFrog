import os
import subprocess
import sys
import tempfile
import time
import smbus2

BUSSES=[0, 10]
RESULT_FILE = "/run/hardware.env"
 
# Order matters: first address that ACKs wins.
MODELS = (("B0444", 0x0C, "arducam-pivariety"), ("B0568", 0x1A, "imx335"))

def sh(*args):
    return subprocess.run(args, capture_output=True, text=True)

def ensure_power_off_on_halt():
    """Make the bootloader cut all PMIC outputs (including 3V3) on halt, so the
    status LED board and other 3V3 peripherals switch off after shutdown and the
    standby battery drain is minimal. Idempotent: the EEPROM is only written when
    the setting is missing or different. A change is staged by rpi-eeprom-config
    and takes effect after the next reboot."""
    current = sh("rpi-eeprom-config")
    if current.returncode != 0:
        print(f"Could not read bootloader config: {current.stderr.strip()}")
        return
    lines = current.stdout.splitlines()
    if any(line.strip() == "POWER_OFF_ON_HALT=1" for line in lines):
        print("Bootloader already set to POWER_OFF_ON_HALT=1")
        return
    # settings before the first [section] apply to all boards
    lines = ["POWER_OFF_ON_HALT=1"] + [l for l in lines if not l.strip().startswith("POWER_OFF_ON_HALT=")]
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
        f.write("\n".join(lines) + "\n")
    result = sh("rpi-eeprom-config", "--apply", f.name)
    os.unlink(f.name)
    if result.returncode == 0:
        print("Staged bootloader update: POWER_OFF_ON_HALT=1 (applies after next reboot)")
    else:
        print(f"Failed to stage bootloader update: {result.stderr.strip()}")


try:
    ensure_power_off_on_halt()
except Exception as e:  # never let this stop camera detection
    print(f"Error checking bootloader config: {e}")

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

