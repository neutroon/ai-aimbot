import pygetwindow
import time
import mss
import numpy as np
from typing import Union, Any

# Could be do with
# from config import *
# But we are writing it out for clarity for new devs
from config import screenShotHeight, screenShotWidth

class MSSCamera:
    def __init__(self, region, target_fps=120):
        self.sct = mss.mss()
        self.region = region
        self.target_fps = target_fps
        self.last_frame = None
        
    def start(self, target_fps=120, video_mode=True):
        self.target_fps = target_fps
        
    def get_latest_frame(self):
        try:
            # Capture the screen region
            screenshot = self.sct.grab(self.region)
            # Convert to numpy array
            frame = np.array(screenshot)
            # Convert from BGRA to BGR if needed
            if frame.shape[2] == 4:
                frame = frame[:, :, :3]
            self.last_frame = frame
            return frame
        except Exception as e:
            print(f"Screenshot error: {e}")
            return self.last_frame if self.last_frame is not None else np.zeros((screenShotHeight, screenShotWidth, 3), dtype=np.uint8)
    
    def stop(self):
        if hasattr(self, 'sct'):
            self.sct.close()

def gameSelection() -> (Any, int, Union[int, None]):
    # Selecting the correct game window
    try:
        videoGameWindows = pygetwindow.getAllWindows()
        print("=== All Windows ===")
        for index, window in enumerate(videoGameWindows):
            # only output the window if it has a meaningful title
            if window.title != "":
                print("[{}]: {}".format(index, window.title))
        # have the user select the window they want
        try:
            userInput = int(input(
                "Please enter the number corresponding to the window you'd like to select: "))
        except ValueError:
            print("You didn't enter a valid number. Please try again.")
            return
        # "save" that window as the chosen window for the rest of the script
        videoGameWindow = videoGameWindows[userInput]
    except Exception as e:
        print("Failed to select game window: {}".format(e))
        return None

    # Activate that Window
    activationRetries = 30
    activationSuccess = False
    while (activationRetries > 0):
        try:
            videoGameWindow.activate()
            activationSuccess = True
            break
        except pygetwindow.PyGetWindowException as we:
            print("Failed to activate game window: {}".format(str(we)))
            print("Trying again... (you should switch to the game now)")
        except Exception as e:
            print("Failed to activate game window: {}".format(str(e)))
            print("Read the relevant restrictions here: https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-setforegroundwindow")
            activationSuccess = False
            activationRetries = 0
            break
        # wait a little bit before the next try
        time.sleep(3.0)
        activationRetries = activationRetries - 1
    # if we failed to activate the window then we'll be unable to send input to it
    # so just exit the script now
    if activationSuccess == False:
        return None
    print("Successfully activated the game window...")

    # Starting screenshoting engine
    left = ((videoGameWindow.left + videoGameWindow.right) // 2) - (screenShotWidth // 2)
    top = videoGameWindow.top + \
        (videoGameWindow.height - screenShotHeight) // 2
    right, bottom = left + screenShotWidth, top + screenShotHeight

    region = {"left": left, "top": top, "width": screenShotWidth, "height": screenShotHeight}

    # Calculating the center Autoaim box
    cWidth: int = screenShotWidth // 2
    cHeight: int = screenShotHeight // 2

    print(f"({left}, {top}, {right}, {bottom})")

    camera = MSSCamera(region=region)
    if camera is None:
        print("MSS Camera failed to initialize!")
        return
    camera.start(target_fps=120, video_mode=True)

    return camera, cWidth, cHeight