"""
Virtual Gesture Control with Screenshot, Open Website, Clickable Pointer,
Lock Screen (👍), Show Desktop (☝️), Brightness Control (Index + Thumb Pinch Zoom)
Requirements:
  pip install opencv-python mediapipe pyautogui numpy comtypes pycaw wmi

Run:
  python virtual_gesture_control_safe.py
Press 'q' to quit.
"""

import time
import cv2
import numpy as np
import pyautogui
import mediapipe as mp
from math import hypot
from ctypes import cast, POINTER
from comtypes import CLSCTX_ALL
import os
import webbrowser
from datetime import datetime

# -----------------------
# Try to import pycaw for Windows volume control
# -----------------------
try:
    from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
    PYCAW_AVAILABLE = True
except Exception:
    PYCAW_AVAILABLE = False

# -----------------------
# Try to import WMI for brightness control
# -----------------------
try:
    import wmi
    WMI_AVAILABLE = True
    wmi_interface = wmi.WMI(namespace='wmi')
    methods = wmi_interface.WmiMonitorBrightnessMethods()[0]
except Exception:
    WMI_AVAILABLE = False

# -----------------------
# MediaPipe hand detector
# -----------------------
mp_hands = mp.solutions.hands
hands = mp_hands.Hands(
    static_image_mode=False,
    max_num_hands=1,
    min_detection_confidence=0.7,
    min_tracking_confidence=0.7,
    model_complexity=1
)
mp_draw = mp.solutions.drawing_utils

# -----------------------
# Audio control (pycaw)
# -----------------------
if PYCAW_AVAILABLE:
    devices = AudioUtilities.GetSpeakers()
    interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
    volume = cast(interface, POINTER(IAudioEndpointVolume))
    vol_range = volume.GetVolumeRange()
    min_vol, max_vol = vol_range[0], vol_range[1]
else:
    min_vol = -65.25
    max_vol = 0.0

# -----------------------
# Screen & Webcam setup
# -----------------------
SCREEN_WIDTH, SCREEN_HEIGHT = pyautogui.size()

cap = cv2.VideoCapture(0)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
cap.set(cv2.CAP_PROP_FPS, 60)

# -----------------------
# Parameters & Modes
# -----------------------
prev_x, prev_y = 0, 0
smoothening = 7
frame_reduction = 100

MODES = {
    5: "Pointer Mode",
    4: "Volume Mode",
    3: "Screenshot Mode",
    2: "Scroll Mode"
}

current_mode = "Pointer Mode"
mode_switch_cooldown = 0
action_cooldown = 0
click_cooldown = 0
COOLDOWN_TIME = 20

MODE_COLORS = {
    "Pointer Mode": (0, 255, 0),
    "Volume Mode": (255, 0, 0),
    "Screenshot Mode": (0, 255, 255),
    "Scroll Mode": (0, 0, 255),
    "Open Website": (255, 128, 0),
    "Show Desktop": (0, 128, 255),
    "Lock Screen": (128, 0, 255),
    "Brightness Mode": (255, 255, 0),
    "Error Mode": (0, 0, 0)
}

# -----------------------
# Utility functions
# -----------------------
def calculate_distance(p1, p2):
    return hypot(p1[0] - p2[0], p1[1] - p2[1])

def count_raised_fingers(lm_dict):
    fingers = []
    try:
        fingers.append(1 if lm_dict[4][0] < lm_dict[3][0] else 0)
    except KeyError:
        fingers.append(0)
    for tip_id in (8, 12, 16, 20):
        try:
            fingers.append(1 if lm_dict[tip_id][1] < lm_dict[tip_id - 2][1] else 0)
        except KeyError:
            fingers.append(0)
    return fingers

def draw_mode_interface(img, mode, current_pos=None):
    color = MODE_COLORS.get(mode, (255, 255, 255))
    cv2.rectangle(img, (10, 10), (550, 80), (0, 0, 0), -1)
    cv2.putText(img, f"Mode: {mode}", (20, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.9, color, 2)
    if mode == "Error Mode":
        cv2.putText(img, "Error: Unrecognized Gesture!", (470, 45),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
    if current_pos:
        cv2.circle(img, current_pos, 10, color, -1)
        cv2.circle(img, current_pos, 20, color, 2)

# -----------------------
# Main loop
# -----------------------
print("Starting Virtual Gesture Control (Pointer, Screenshot, Website, Lock, Show Desktop, Brightness). Press 'q' to quit.")

while True:
    success, img = cap.read()
    if not success:
        print("Failed to read from camera.")
        break

    img = cv2.flip(img, 1)
    h, w, _ = img.shape
    rgb_img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    results = hands.process(rgb_img)

    lm_dict = {}
    current_pos = None

    if results.multi_hand_landmarks:
        hand_landmark = results.multi_hand_landmarks[0]
        mp_draw.draw_landmarks(img, hand_landmark, mp_hands.HAND_CONNECTIONS)
        for id, lm in enumerate(hand_landmark.landmark):
            cx, cy = int(lm.x * w), int(lm.y * h)
            lm_dict[id] = (cx, cy, lm.z)

    if lm_dict:
        fingers = count_raised_fingers(lm_dict)
        total_fingers = sum(fingers)

        index_tip = lm_dict.get(8)
        wrist = lm_dict.get(0)
        thumb_tip = lm_dict.get(4)

        # 👍 Lock Screen
        if fingers == [1,0,0,0,0] and thumb_tip and wrist:
            if thumb_tip[1] < wrist[1] - 20:
                current_mode = "Lock Screen"

        # ☝️ Show Desktop
        elif fingers == [0,1,0,0,0]:
            current_mode = "Show Desktop"

        # 🤘 Open Website
        elif fingers == [1,1,0,0,1]:
            current_mode = "Open Website"

        # ✌ Brightness Mode (Index + Thumb only up)
        elif fingers == [1,1,0,0,0]:
            current_mode = "Brightness Mode"

        # Other modes
        elif mode_switch_cooldown == 0:
            if total_fingers in MODES:
                current_mode = MODES[total_fingers]
            else:
                current_mode = "Error Mode"
            mode_switch_cooldown =  COOLDOWN_TIME
        else:
            mode_switch_cooldown = max(0, mode_switch_cooldown - 1)

        if index_tip:
            current_pos = (index_tip[0], index_tip[1])

        # -----------------------
        # Mode Actions
        # -----------------------
        if current_mode != "Error Mode" and index_tip:
            if current_mode == "Pointer Mode":
                x1, y1, _ = index_tip
                screen_x = int(np.interp(x1, (frame_reduction, w - frame_reduction), (0, SCREEN_WIDTH)))
                screen_y = int(np.interp(y1, (frame_reduction, h - frame_reduction), (0, SCREEN_HEIGHT)))
                curr_x = prev_x + (screen_x - prev_x) / smoothening
                curr_y = prev_y + (screen_y - prev_y) / smoothening
                try:
                    pyautogui.moveTo(curr_x, curr_y)
                except:
                    pass
                prev_x, prev_y = curr_x, curr_y

                if lm_dict.get(4) and click_cooldown == 0:
                    distance = calculate_distance((index_tip[0], index_tip[1]),
                                                  (thumb_tip[0], thumb_tip[1]))
                    if distance < 40:
                        pyautogui.click()
                        click_cooldown = 15
                        print("[✔] Clicked")

            elif current_mode == "Volume Mode" and PYCAW_AVAILABLE and lm_dict.get(4) and lm_dict.get(8):
                distance = calculate_distance((thumb_tip[0], thumb_tip[1]), (index_tip[0], index_tip[1]))
                vol = np.clip(np.interp(distance, [20,200],[min_vol,max_vol]), min_vol, max_vol)
                try:
                    volume.SetMasterVolumeLevel(float(vol), None)
                except: pass
                vol_per = int(np.interp(distance,[20,200],[0,100]))
                cv2.rectangle(img,(50,150),(85,400),(0,255,0),3)
                vol_bar = int(np.interp(distance,[20,200],[400,150]))
                cv2.rectangle(img,(50,vol_bar),(85,400),(0,255,0),cv2.FILLED)
                cv2.putText(img,f"{vol_per}%",(40,430),cv2.FONT_HERSHEY_COMPLEX,1,(0,255,0),2)

            elif current_mode == "Brightness Mode" and WMI_AVAILABLE and lm_dict.get(4) and lm_dict.get(8):
                distance = calculate_distance((thumb_tip[0], thumb_tip[1]), (index_tip[0], index_tip[1]))
                brightness = int(np.interp(distance, [20,200],[0,100]))
                try:
                    methods.WmiSetBrightness(brightness, 0)
                except: pass
                cv2.rectangle(img,(100,150),(135,400),(255,255,0),3)
                bright_bar = int(np.interp(distance,[20,200],[400,150]))
                cv2.rectangle(img,(100,bright_bar),(135,400),(255,255,0),cv2.FILLED)
                cv2.putText(img,f"{brightness}%",(90,430),cv2.FONT_HERSHEY_COMPLEX,1,(255,255,0),2)

            elif current_mode == "Screenshot Mode" and action_cooldown==0:
                now = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
                filename = f"screenshot_{now}.png"
                pyautogui.screenshot(filename)
                print(f"[✔] Screenshot saved: {filename}")
                action_cooldown = 50

            elif current_mode == "Scroll Mode":
                index_y = index_tip[1]
                scroll_zone_middle = h // 2
                scroll_amount = int((index_y - scroll_zone_middle)/5)
                if abs(scroll_amount) > 2:
                    try:
                        pyautogui.scroll(-scroll_amount*3)
                    except: pass

            elif current_mode == "Open Website" and action_cooldown==0:
                try:
                    webbrowser.open("https://srkv.org/")
                    print("[✔] Website opened: SRKV")
                except Exception as e:
                    print("[✖] Failed to open website:", e)
                action_cooldown = 50

            elif current_mode == "Show Desktop" and action_cooldown==0:
                try:
                    pyautogui.hotkey('win','d')
                    print("[✔] Desktop Shown (All windows minimized)")
                except Exception as e:
                    print("[✖] Failed to show desktop:", e)
                action_cooldown = 50

            elif current_mode == "Lock Screen" and action_cooldown==0:
                try:
                    print("[✔] Locking Windows...")
                    os.system("rundll32.exe user32.dll,LockWorkStation")
                except Exception as e:
                    print("[✖] Failed to lock screen:", e)
                action_cooldown = 50

    else:
        mode_switch_cooldown = max(0, mode_switch_cooldown - 1)

    action_cooldown = max(0, action_cooldown-1)
    click_cooldown = max(0, click_cooldown-1)

    draw_mode_interface(img,current_mode,current_pos)
    help_texts = [
        "5 fingers: Pointer Mode",
        "4 fingers: Volume Mode",
        "3 fingers: Screenshot",
        "2 fingers: Scroll Mode",
        "☝️ Only Index Up: Show Desktop",
        "🤘 Gesture: Open SRKV Website",
        "👍 Gesture: Lock Screen",
        "✌ Index+Thumb: Brightness Control",
        "Pinch (Index + Thumb close): Click",
        "Press 'q' to quit"
    ]
    for i, txt in enumerate(help_texts):
        cv2.putText(img,txt,(10,h-20-i*25),cv2.FONT_HERSHEY_SIMPLEX,0.55,(255,255,255),1)

    cv2.imshow("Virtual Gesture Control", img)
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
hands.close()
cv2.destroyAllWindows()
