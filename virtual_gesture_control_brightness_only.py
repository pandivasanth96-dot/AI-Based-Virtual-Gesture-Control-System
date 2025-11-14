# virtual_gesture_control_brightness_distance.py
"""
Virtual Gesture Control - Brightness Control using Thumb-Index Distance
Requirements:
  pip install opencv-python mediapipe screen-brightness-control numpy

Run:
  python virtual_gesture_control_brightness_distance.py
Press 'q' to quit.
"""

import cv2
import mediapipe as mp
import numpy as np
from math import hypot

# Brightness Control Library
try:
    import screen_brightness_control as sbc
    BRIGHTNESS_AVAILABLE = True
except Exception:
    BRIGHTNESS_AVAILABLE = False

# Mediapipe setup
mp_hands = mp.solutions.hands
hands = mp_hands.Hands(
    max_num_hands=1,
    min_detection_confidence=0.7,
    min_tracking_confidence=0.7
)
mp_draw = mp.solutions.drawing_utils

cap = cv2.VideoCapture(0)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

print("Starting Brightness Control with Distance Gesture. Press 'q' to quit.")

while True:
    ret, frame = cap.read()
    if not ret:
        break
    frame = cv2.flip(frame, 1)
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    result = hands.process(rgb)

    h, w, _ = frame.shape
    brightness_value = None

    if result.multi_hand_landmarks:
        hand_landmarks = result.multi_hand_landmarks[0]
        mp_draw.draw_landmarks(frame, hand_landmarks, mp_hands.HAND_CONNECTIONS)

        # Thumb tip (4), Index tip (8)
        thumb_tip = hand_landmarks.landmark[4]
        index_tip = hand_landmarks.landmark[8]
        x1, y1 = int(thumb_tip.x * w), int(thumb_tip.y * h)
        x2, y2 = int(index_tip.x * w), int(index_tip.y * h)

        # Draw points and connecting line
        cv2.circle(frame, (x1, y1), 10, (255, 0, 0), cv2.FILLED)
        cv2.circle(frame, (x2, y2), 10, (255, 0, 0), cv2.FILLED)
        cv2.line(frame, (x1, y1), (x2, y2), (0, 255, 0), 3)

        # Calculate distance between thumb & index
        length = hypot(x2 - x1, y2 - y1)

        # Map the distance to brightness range
        brightness_value = int(np.clip(np.interp(length, [30, 200], [0, 100]), 0, 100))

        if BRIGHTNESS_AVAILABLE:
            try:
                sbc.set_brightness(brightness_value)
            except Exception:
                pass

        # Display brightness value
        cv2.putText(frame, f'Brightness: {brightness_value} %', (50, 50),
                    cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 3)

        # Show a visual bar on screen
        bar_top, bar_bottom = 150, 400
        bar_level = int(np.interp(brightness_value, [0, 100], [bar_bottom, bar_top]))
        cv2.rectangle(frame, (50, bar_top), (85, bar_bottom), (0, 255, 255), 3)
        cv2.rectangle(frame, (50, bar_level), (85, bar_bottom), (0, 255, 255), cv2.FILLED)

    cv2.imshow("Brightness Control", frame)
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()
