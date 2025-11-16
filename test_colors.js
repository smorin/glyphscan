// Test JavaScript file with numeric hex literals and bit-packing

// 32-bit hex literals (0xAARRGGBB)
const transparentRed = 0x80FF0000;   // 50% alpha red
const opaqueBlue = 0xFF0000FF;       // 100% alpha blue
const transparentGreen = 0x4000FF00; // 25% alpha green

// 24-bit hex literals (0xRRGGBB)
const red = 0xFF0000;
const green = 0x00FF00;
const blue = 0x0000FF;
const white = 0xFFFFFF;
const black = 0x000000;

// With underscores (newer JS syntax)
const magenta = 0xFF_00_FF;
const cyan = 0x00_FF_FF;

// 16-bit colors (context required)
const rgb565_color = 0xF800;  // Red in RGB565 format
const pixel_data = 0x07E0;    // Green in RGB565

// Bit-packing expressions
const packedColor1 = (0xFF << 24) | (0x80 << 16) | (0x40 << 8) | 0x20;
const packedColor2 = (alpha << 24) | (red << 16) | (green << 8) | blue;
const color = (r << 16) | (g << 8) | b;

// Not colors (should not match)
const notColor = 0x12;      // Too short
const address = 0xDEADBEEF;  // Not a color pattern
EOF < /dev/null