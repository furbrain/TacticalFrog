# TacticalFrog User Manual

TacticalFrog is a handheld cave-surveying device. It uses a pair of cameras and a motion sensor (IMU) to
build a 3D map of a passage as you walk through it. You control recording with the buttons on the device,
and you review, name and process your recordings in a web page served by the device itself, from any phone,
tablet or laptop.

---

## 1. The controls

The device has two buttons of different sizes. A single, quick press is all either of them needs.

| Button                            | What it does                                              |
|-----------------------------------|-----------------------------------------------------------|
| **Short button** (the smaller one) | Power: turns the device on, and turns it off again.      |
| **Long button** (the longer one)   | Starts a recording, and stops it again.                  |

The device also has a **beeper**, a **status light** that shows how a recording is going, and three
**rear lights** on the back (power, activity and charging). Together they tell you what the device is doing
without having to look at a screen (see [Section 4](#4-lights-and-sounds)).

---

## 2. Turning the device on and off

### Turning on

1. Press the **short (power) button**.
   The green power light on the back comes on, and the yellow activity light flickers as the device starts.
2. Wait while the device starts up. This takes a little while (allow about a minute).
3. When it is ready, it plays a short rising tune (four notes going up). The device is now idle and
   ready to record, and its Wi-Fi hotspot is available (see [Section 5](#5-connecting-to-the-web-interface)).

### Turning off

1. If you are recording, stop the recording first and wait for the single short beep that says it has been
   saved (see [Section 3](#3-recording-a-survey)).
2. Press the **short (power) button** once. The device plays a falling tune and shuts itself down safely.
3. Wait until the yellow activity light has stopped flickering and the green power light has gone out
   before putting the device away or unplugging the battery.

> **Only if the device has stopped responding:** press and hold the short (power) button until it switches
> off. This cuts the power without shutting down properly, so a recording in progress may be lost.

---

## 3. Recording a survey

### Starting a recording

1. Make sure the passage is well lit. The cameras need light to see detail on the walls: a head torch with a
   wide, even flood beam works much better than a narrow spot beam.
2. Press the **long (recording) button**. The device plays the rising tune and starts recording.
3. Hold the device steady for a moment so it can lock on, then move slowly and smoothly along the passage,
   keeping the cameras pointed at the walls, floor or roof rather than into empty space.

### While recording

Listen to the beeper and watch the light (see [Section 4](#4-lights-and-sounds)):

- A steady **"bop" once a second** (green light) means all is well: the device is tracking.
- **Rapid high "bips"** (yellow light) mean it is struggling to keep its place. Slow down, and point the
  cameras at a part of the passage with more visible texture.
- A **falling two-note "sad" sound** (red light) means it has lost track. Stop, go back a little to an area
  you have already recorded, and hold still until the steady bop returns. The device tries to recognise
  where it is and carry on the same map.

### Stopping a recording

1. Press the **long (recording) button** again.
2. The device plays a falling tune (four notes going down) while it saves the recording. **Do not turn the
   device off while it is saving.**
3. A single short high beep tells you the recording has been saved and the device is idle again.

Each recording is saved as a new *trip*, named `trip_001`, `trip_002` and so on. You can rename it later in
the web interface.

You can also start and stop recordings from the **Capture** tab of the web interface. The long button and the
web page do exactly the same thing, so you can mix them freely: for example start with the button and stop from
the web page.

---

## 4. Lights and sounds

### Sounds

| Sound                                     | Meaning                                                   |
|-------------------------------------------|-----------------------------------------------------------|
| Rising four-note tune                     | Device ready after switching on, or recording started.    |
| Falling four-note tune after pressing the power button | Device shutting down.                       |
| "Bop" about once a second (while recording) | Tracking well.                                          |
| Rapid high "bip"s (while recording)       | Tracking is weak: the device is trying to recover.        |
| Falling two-note "sad" sound              | Tracking lost.                                            |
| Falling four-note tune after pressing the long button | Recording stopping: saving data, wait.       |
| Single short high beep                    | Recording saved, device idle.                             |

### Rear lights

The three lights on the back of the device show its power and charging state at any time:

| Light      | Meaning                                                                                   |
|------------|-------------------------------------------------------------------------------------------|
| **Green**  | Power: on while the device is switched on and running.                                    |
| **Yellow** | Activity: flickers when the device reads or writes its storage, for example while starting up, saving a recording or shutting down. |
| **Blue**   | Charging: on steadily while the battery is charging, off when charging has finished (or no charger is connected). If it **blinks**, the charger has detected a fault: unplug the charger and check the cable and power supply. |

### Status light (while recording)

| Light                    | Meaning                                       |
|--------------------------|-----------------------------------------------|
| Slow green "breathing"   | Tracking well.                                |
| Flashing yellow          | Tracking is weak: the device is trying to recover. |
| Flashing red             | Tracking lost.                                |
| Slow blue "breathing"    | Waiting: no tracking information yet (for example just after starting). |

---

## 5. Connecting to the web interface

### Using the device's own hotspot (in the cave or in the field)

When it is not connected to another network, the device creates its own Wi-Fi network:

1. On your phone, tablet or laptop, open the Wi-Fi settings and join the network called
   **`TacticalFrog`**. It is an open network: no password is needed.
2. Your phone may warn that the network has "no internet". That is expected: choose to stay connected.
   (On some phones you may need to turn off mobile data, or tell the phone to "use this network anyway",
   so that it sends web traffic to the device.)
3. Open a web browser and go to **`http://10.42.0.1/`**

> **Tip:** type `http://` at the start. The device does not use `https://`, and some browsers will fail to
> open the page if they try that first.

### On your home or club Wi-Fi

You can connect the device to an ordinary Wi-Fi network (see [Section 10](#10-wi-fi-setup)), which is handy
for processing and downloading recordings at home. Once it is on that network, connect your computer or
phone to the same network and browse to the device by name, for example **`http://frog.local/`**.
If the name does not work (some Android devices and older Windows computers do not support `.local` names),
look up the device's address in your router's list of connected devices and type that in instead.

If the device cannot join the network it falls back to its own `TacticalFrog` hotspot, so you are never
locked out.

---

## 6. The web interface at a glance

The main page has a title bar and a row of tabs:

- **Capture**: start and stop recordings and watch the map being built live.
- **Recordings**: list, rename, delete and open your recordings.
- **Settings**: your FrogCore account and Wi-Fi setup.
- **Calibrate**: a menu of calibration steps (normally only needed after repairs or if accuracy is poor).

In the top right-hand corner of every page is the **battery indicator**:

| Badge colour | Meaning                                   |
|--------------|-------------------------------------------|
| Green 🔋     | Battery above 30%.                        |
| Yellow 🔋    | 30% or less.                              |
| Red 🔋       | 15% or less: finish up and recharge soon. |
| Blue ⚡      | Charging.                                 |
| Grey         | No recent battery reading (the page may have lost contact with the device). |

Hover over (or tap) the badge to see the voltage, current and temperature.

---

## 7. Capture tab

This tab shows:

- **Start** and **Stop** buttons. Only the one that makes sense is enabled: Start when idle, Stop while recording.
- A **status badge**:

  | Status                              | Meaning                                         |
  |-------------------------------------|-------------------------------------------------|
  | Idle                                | Ready to record.                                |
  | Recording · tracking                | Recording, tracking well.                       |
  | Recording · trying to connect       | Recording, tracking weak.                       |
  | Recording · map lost                | Recording, tracking lost.                       |
  | Recording · not tracking            | Recording, but not yet tracking (starting up).  |
  | Stopping and saving…                | Saving the recording: wait.                     |
  | Calibration mode                    | A calibration page is in use.                   |

- A **3D view** of the map as it is built: the points the device has found on the cave walls, and markers
  showing where the camera has been. Drag to rotate, scroll or pinch to zoom.
- A **live camera image** showing the features the device is tracking.

Leaving the Capture tab does not stop a recording; it keeps going until you press Stop or the long button.

---

## 8. Recordings tab

Each recording is listed with its **name**, its **size**, and these buttons:

- **Slideshow**: opens a new browser tab that plays back the key images captured in the recording.
- **Rename**: give the recording a meaningful name (for example the cave and passage name).
- **Delete**: permanently removes the recording. You will be asked to confirm. This cannot be undone.

Click a recording's **name** to open its model page (see [Section 9](#9-model-page)).

Other buttons at the top of the list:

- **Refresh**: reloads the list, for example after a new recording has been saved.
- **New combined model…**: joins several recordings together into one larger model, for example several
  trips into different parts of the same cave. Enter a name and press **Create**; you then choose which
  recordings to include on the new model's page.

### Downloading files

All recordings and models can be browsed and downloaded directly:

- In a web browser, go to **`http://<device address>/files/`** (for example `http://10.42.0.1/files/`).
- As a network folder (read only), connect to the `trips` share:
  - **macOS / Linux:** `smb://frog.local/trips` (or the device's IP address).
  - **Windows:** `\\frog.local\trips` (or `\\<IP address>\trips`). Windows asks for a login: use the user
    name **`frog`** and the password you have been given for the device, leave the domain as `WORKGROUP`,
    and tick "Remember".

---

## 9. Model page

The model page shows everything about one recording, and lets you turn it into 3D models.

### Details

Shows the number of **keyframes** (images used to build the map), **points**, and **submaps** (separate
pieces of map, created when tracking was lost and could not be recovered). Press **Get info** to bring these
figures, the track, and the survey overlay up to date.

### 3D viewer

Use the buttons above the viewer to choose what to look at:

| Button        | Shows                                                              |
|---------------|--------------------------------------------------------------------|
| Point cloud   | The raw points found during recording (quick to make).             |
| Coarse shape  | A rough solid model of the passage.                                |
| Coarse photo  | The rough model, coloured with the camera images.                  |
| HiRes shape   | A detailed solid model.                                            |
| HiRes photo   | The detailed model, coloured with the camera images.               |

and you can switch on these overlays:

- **Track**: the path you took through the cave.
- **Survey**: your survey legs, if you have added survey data (see below).

If a model has not been made yet, a yellow **Generate** button appears. Press it to start making it.
Progress is shown in the **Output** box below the viewer, and **Abort** stops a job that is running. The
photo and HiRes models take a long time to make, so it is best to do this with the device on charge
(the blue light on the back shows that it is charging).

Viewer controls: drag to rotate, right-drag to pan, scroll or pinch to zoom. **Reset view** brings the model
back into the middle of the screen. **Cull back faces** hides the back of the walls, which makes it easier
to see into the passage from outside.

### Survey

If you also surveyed the passage with a conventional instrument, you can add that survey to line up and
check the model:

- paste the survey (in Survex `.svx` format) into the text box, **or** choose an `.svx` file;
- then press **Save survey**.

The survey then appears as the **Survey** overlay.

### Combined models

A combined model's page has an extra **Sub-surveys** panel:

1. Press **Add link** and choose two recordings that overlap (cover some of the same passage). Add a link
   for each pair that overlaps; loops and branches are fine.
2. Choose whether each sub-survey has its own survey data, or they all share a single survey.
3. Press **Save**, then **Combine**. Combining is slow and uses a lot of memory.

### FrogCore

If you have a FrogCore account (see [Section 10](#10-settings-tab)), the **FrogCore** panel lets you
**Upload** the recording to FrogCore and then **Build** it there, which is faster than processing on the
device. This needs the device to be on a Wi-Fi network with internet access.

---

## 10. Settings tab

### FrogCore account

Press **FrogCore Account**, enter your user name and password, and press **Save**. The device checks the
login before saving it. The password is stored on the device and never shown again; leave the password box
empty to keep the current one.

### Wi-Fi setup

Press **Wi-Fi Setup** to connect the device to another Wi-Fi network:

1. The page shows the current connection and a list of nearby networks, strongest first. Press
   **Refresh** to scan again.
2. Tap a network. If it needs a password, type it in and press **Connect**. Networks you have used before
   are marked **saved** and connect without asking for the password again.
3. **Your browser will lose contact with the device** at this point: the device has only one Wi-Fi radio,
   so it switches off its hotspot to join the new network. This is normal.
   - **If it works**, the device is now on the new network. Join your phone or computer to the same network
     and go to `http://frog.local/` (see [Section 5](#5-connecting-to-the-web-interface)).
   - **If it fails** (wrong password, or no signal), the device goes back to its previous connection, or to
     its `TacticalFrog` hotspot, within about 35 seconds. Rejoin it and the Wi-Fi page shows what went
     wrong.

Other options:

- **Disconnect**: drops the current connection.
- The **bin icon** next to a saved network forgets it (you'll need its password to join it again). You can't
  forget the network the device is currently using.

---

## 11. Calibration

The device is calibrated before it is supplied. You only need to recalibrate after a repair, after a hard
knock, or if the models are noticeably distorted or the device repeatedly loses track in good conditions.

Choosing any page from the **Calibrate** menu switches the device into calibration mode (if a recording is
in progress you will be asked whether to stop it first). Leaving the calibration pages returns the device to
idle.

Work through the steps in order:

1. **Magnetometer**: slowly turn the device through every orientation (all directions, upside down and on
   its sides) away from metal objects, until the dots in the 3D view form an even ball. Then press
   **Calibrate Magnetometer**.
2. **Accelerometer**: place the device still in a number of different orientations (on each face and at
   angles), pausing in each. Then press **Calibrate Accelerometer**.
3. **Left Lens** / **Right Lens**: you need the printed calibration pattern. Press **Calibrate**, then move
   the pattern around in front of that camera, at different distances and angles and covering all parts of
   the image. The camera image shows the pattern being detected, and the button counts the images collected
   ("Progress: …"). When you have plenty, press the button again to finish; it shows "Running Calibration"
   and then reports success.
4. **Left to Right**: as above, but hold the pattern where **both** cameras can see it.
5. **Left to IMU** (shown as *RGB to IMU Calibration*): as above, moving the device around while the
   pattern stays still and in view.

**Reset** on the magnetometer and accelerometer pages discards the readings collected so far, so you can
start that step again.

---

## 12. Troubleshooting

| Problem | What to try |
|---------|-------------|
| Can't see the `TacticalFrog` network | Wait a minute after switching on. If the device was set up to join another Wi-Fi network, it uses that instead of the hotspot when the network is in range. |
| Joined `TacticalFrog` but the page won't load | Make sure you typed `http://10.42.0.1/` (with `http://`). Turn off mobile data, or tell your phone to stay on the network without internet. |
| Status badge says "Waiting for status…" | The device is still starting up, or the page has lost contact. Wait, then reload the page. |
| Device keeps losing track | Improve the lighting (a wide flood beam is best), move more slowly, and keep the cameras pointed at textured rock rather than into open space, water or mud. |
| Recording doesn't appear in the list | Wait for the single beep after stopping, then press **Refresh**. |
| Blue light blinks while charging | The charger has detected a fault. Unplug it, check the cable and power supply, and try again. |
| Battery badge is grey | The page can't get readings from the device: check the Wi-Fi connection and reload the page. |
