import onnxruntime as ort
import numpy as np
import gc
import numpy as np
import cv2
import time
import win32api
import win32con
import win32gui
import pandas as pd
from utils.general import (cv2, non_max_suppression, xyxy2xywh)
import torch
import ctypes
from ctypes import wintypes

# Could be do with
# from config import *
# But we are writing it out for clarity for new devs
from config import aaMovementAmp, useMask, maskHeight, maskWidth, aaQuitKey, confidence, headshot_mode, cpsDisplay, visuals, onnxChoice, centerOfScreen
import gameSelection

def get_mouse_pos():
    """Get current mouse position"""
    point = wintypes.POINT()
    ctypes.windll.user32.GetCursorPos(ctypes.byref(point))
    return point.x, point.y

def move_mouse_absolute(x, y):
    """Move mouse to absolute position"""
    ctypes.windll.user32.SetCursorPos(x, y)

def move_mouse_sendinput(dx, dy):
    """Alternative mouse movement using SendInput for games that block SetCursorPos"""
    extra = ctypes.c_ulong(0)
    ii_ = ctypes.windll.user32.SendInput
    
    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [("dx", ctypes.c_long),
                    ("dy", ctypes.c_long),
                    ("mouseData", wintypes.DWORD),
                    ("dwFlags", wintypes.DWORD),
                    ("time", wintypes.DWORD),
                    ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))]
    
    class INPUT(ctypes.Structure):
        class _INPUT(ctypes.Union):
            _fields_ = [("mi", MOUSEINPUT)]
        
        _anonymous_ = ("_input",)
        _fields_ = [("type", wintypes.DWORD),
                    ("_input", _INPUT)]
    
    input_obj = INPUT()
    input_obj.type = 0  # INPUT_MOUSE
    input_obj.mi.dx = dx
    input_obj.mi.dy = dy
    input_obj.mi.mouseData = 0
    input_obj.mi.dwFlags = 0x0001  # MOUSEEVENTF_MOVE
    input_obj.mi.time = 0
    input_obj.mi.dwExtraInfo = ctypes.pointer(extra)
    
    ii_(1, ctypes.pointer(input_obj), ctypes.sizeof(input_obj))

def focus_game_window():
    """Try to keep the game window focused"""
    try:
        # Get the foreground window
        hwnd = win32gui.GetForegroundWindow()
        if hwnd:
            win32gui.SetForegroundWindow(hwnd)
    except:
        pass

def main():
    # External Function for running the game selection menu (gameSelection.py)
    camera, cWidth, cHeight = gameSelection.gameSelection()
    
    if camera is None:
        return

    # Used for forcing garbage collection
    count = 0
    sTime = time.time()

    # Choosing the correct ONNX Provider based on config.py
    onnxProvider = ""
    if onnxChoice == 1:
        onnxProvider = "CPUExecutionProvider"
    elif onnxChoice == 2:
        onnxProvider = "DmlExecutionProvider"
    elif onnxChoice == 3:
        import cupy as cp
        onnxProvider = "CUDAExecutionProvider"

    so = ort.SessionOptions()
    so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    ort_sess = ort.InferenceSession('yolov5s320Half.onnx', sess_options=so, providers=[
                                    onnxProvider])

    # Used for colors drawn on bounding boxes
    COLORS = np.random.uniform(0, 255, size=(1500, 3))



    # Main loop Quit if Q is pressed
    last_mid_coord = None
    while win32api.GetAsyncKeyState(ord(aaQuitKey)) == 0:

        # Getting Frame
        npImg = np.array(camera.get_latest_frame())

        from config import maskSide # "temporary" workaround for bad syntax
        if useMask:
            maskSide = maskSide.lower()
            if maskSide == "right":
                npImg[-maskHeight:, -maskWidth:, :] = 0
            elif maskSide == "left":
                npImg[-maskHeight:, :maskWidth, :] = 0
            else:
                raise Exception('ERROR: Invalid maskSide! Please use "left" or "right"')

        # If Nvidia, do this
        if onnxChoice == 3:
            # Normalizing Data
            im = torch.from_numpy(npImg).to('cuda')
            if im.shape[2] == 4:
                # If the image has an alpha channel, remove it
                im = im[:, :, :3,]

            im = torch.movedim(im, 2, 0)
            im = im.half()
            im /= 255
            if len(im.shape) == 3:
                im = im[None]
        # If AMD or CPU, do this
        else:
            # Normalizing Data
            im = np.array([npImg])
            if im.shape[3] == 4:
                # If the image has an alpha channel, remove it
                im = im[:, :, :, :3]
            im = im / 255
            im = im.astype(np.half)
            im = np.moveaxis(im, 3, 1)

        # If Nvidia, do this
        if onnxChoice == 3:
            outputs = ort_sess.run(None, {'images': cp.asnumpy(im)})
        # If AMD or CPU, do this
        else:
            outputs = ort_sess.run(None, {'images': np.array(im)})

        im = torch.from_numpy(outputs[0]).to('cpu')

        pred = non_max_suppression(
            im, confidence, confidence, 0, False, max_det=10)

        targets = []
        for i, det in enumerate(pred):
            s = ""
            gn = torch.tensor(im.shape)[[0, 0, 0, 0]]
            if len(det):
                for c in det[:, -1].unique():
                    n = (det[:, -1] == c).sum()  # detections per class
                    s += f"{n} {int(c)}, "  # add to string

                for *xyxy, conf, cls in reversed(det):
                    targets.append((xyxy2xywh(torch.tensor(xyxy).view(
                        1, 4)) / gn).view(-1).tolist() + [float(conf)])  # normalized xywh

        targets = pd.DataFrame(
            targets, columns=['current_mid_x', 'current_mid_y', 'width', "height", "confidence"])

        center_screen = [cWidth, cHeight]

        # If there are people in the center bounding box
        if len(targets) > 0:
            
            if (centerOfScreen):
                # Compute the distance from the center
                targets["dist_from_center"] = np.sqrt((targets.current_mid_x - center_screen[0])**2 + (targets.current_mid_y - center_screen[1])**2)

                # Sort the data frame by distance from center
                targets = targets.sort_values("dist_from_center")

            # Get the last persons mid coordinate if it exists
            if last_mid_coord:
                targets['last_mid_x'] = last_mid_coord[0]
                targets['last_mid_y'] = last_mid_coord[1]
                # Take distance between current person mid coordinate and last person mid coordinate
                targets['dist'] = np.linalg.norm(
                    targets.iloc[:, [0, 1]].values - targets.iloc[:, [4, 5]], axis=1)
                targets.sort_values(by="dist", ascending=False)

            # Take the first person that shows up in the dataframe (Recall that we sort based on Euclidean distance)
            xMid = targets.iloc[0].current_mid_x
            yMid = targets.iloc[0].current_mid_y

            box_height = targets.iloc[0].height
            if headshot_mode:
                headshot_offset = box_height * 0.38
            else:
                headshot_offset = box_height * 0.2

            mouseMove = [xMid - cWidth, (yMid - headshot_offset) - cHeight]

            # Moving the mouse - Check if RIGHT MOUSE BUTTON is held down
            if win32api.GetAsyncKeyState(0x02) & 0x8000:  # 0x02 = VK_RBUTTON, 0x8000 checks if currently pressed
                
                # Calculate movement relative to capture region center
                # The target coordinates are relative to the 320x320 capture region
                # We need to convert these to actual screen coordinates
                capture_center_x = cWidth  # 160 (center of 320px capture)
                capture_center_y = cHeight  # 160 (center of 320px capture)
                
                # Calculate offset from capture center
                offset_x = xMid - capture_center_x
                offset_y = (yMid - headshot_offset) - capture_center_y
                
                # Apply movement amplifier
                move_x = int(offset_x * aaMovementAmp)
                move_y = int(offset_y * aaMovementAmp)
                
                # Get current mouse position and apply relative movement
                current_x, current_y = get_mouse_pos()
                new_x = current_x + move_x
                new_y = current_y + move_y
                
                # Try both movement methods for maximum compatibility
                move_mouse_absolute(new_x, new_y)  # Method 1: Absolute positioning
                time.sleep(0.001)  # Small delay
                move_mouse_sendinput(move_x, move_y)  # Method 2: Relative SendInput
                
            last_mid_coord = [xMid, yMid]

        else:
            last_mid_coord = None

        # See what the bot sees
        if visuals:
            # Loops over every item identified and draws a bounding box
            for i in range(0, len(targets)):
                halfW = round(targets["width"][i] / 2)
                halfH = round(targets["height"][i] / 2)
                midX = targets['current_mid_x'][i]
                midY = targets['current_mid_y'][i]
                (startX, startY, endX, endY) = int(midX + halfW), int(midY +
                                                                      halfH), int(midX - halfW), int(midY - halfH)

                idx = 0
                # draw the bounding box and label on the frame
                label = "{}: {:.2f}%".format(
                    "Human", targets["confidence"][i] * 100)
                cv2.rectangle(npImg, (startX, startY), (endX, endY),
                              COLORS[idx], 2)
                y = startY - 15 if startY - 15 > 15 else startY + 15
                cv2.putText(npImg, label, (startX, y),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, COLORS[idx], 2)

                
        # Forced garbage cleanup every second
        count += 1
        if (time.time() - sTime) > 1:
            count = 0
            sTime = time.time()
            
            # Try to maintain game window focus
            focus_game_window()

            # Uncomment if you keep running into memory issues
            # gc.collect(generation=0)

        # See visually what the Aimbot sees
        if visuals:
            cv2.imshow('Live Feed', npImg)
            if (cv2.waitKey(1) & 0xFF) == ord('q'):
                exit()
    camera.stop()


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        import traceback
        traceback.print_exception(e)
        print("ERROR: " + str(e))
        print("Ask @Wonder for help in our Discord in the #ai-aimbot channel ONLY: https://discord.gg/rootkitorg")  