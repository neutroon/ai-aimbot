# Portion of screen to be captured (This forms a square/rectangle around the center of screen)
screenShotHeight = 320
screenShotWidth = 320
# Use "left" or "right" for the mask side depending on where the interfering object is, useful for 3rd player models or large guns
# For PUBG Mobile, sometimes useful to mask the weapon on the right side
useMask = False
maskSide = "right"
maskWidth = 100
maskHeight = 250

# Autoaim mouse movement amplifier - Optimized for PUBG Mobile
# Higher value = faster movement to target
aaMovementAmp = 0.2

# Person Class Confidence - Optimized for PUBG Mobile
# Lower value = more sensitive detection (good for distant enemies)
confidence = 0.6

# What key to press to quit and shutdown the autoaim
aaQuitKey = "P"

# If you want to main slightly upwards towards the head - VERY useful for PUBG
headshot_mode = True

# Displays the Corrections per second in the terminal
cpsDisplay = False

# Set to True if you want to get the visuals - Helpful for PUBG debugging
visuals = False

# Smarter selection of people - Prioritizes enemies closer to crosshair center
centerOfScreen = True

# ONNX ONLY - Choose 1 of the 3 below
# 1 - CPU
# 2 - AMD  
# 3 - NVIDIA
onnxChoice = 3