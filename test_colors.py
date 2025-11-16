# Test Python file with color patterns

import matplotlib.pyplot as plt

# Matplotlib single-letter colors
plt.plot(x, y, color='r')  # red
plt.scatter(x, y, c='b')    # blue

# Tab colors
tab_color = 'tab:orange'
plot_color = 'tab:blue'

# XKCD colors
bg_color = 'xkcd:sky blue'
fg_color = 'xkcd:burnt orange'

# Color cycle
cycle_color = 'C0'  # First color in cycle
secondary = 'C1'     # Second color

# RGB arrays and tuples
rgb_array = [255, 128, 0]  # Orange
rgba_array = [255, 0, 0, 0.5]  # Red with alpha
rgb_tuple = (0, 255, 0)  # Green
rgba_tuple = (0, 0, 255, 1.0)  # Blue with alpha

# Color objects
color_dict = {'r': 255, 'g': 128, 'b': 64}
rgba_dict = {'red': 1.0, 'green': 0.5, 'blue': 0.25, 'alpha': 0.8}
