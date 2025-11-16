#!/usr/bin/env -S uv run --script
# /// script
# dependencies = [
#   "chardet",
# ]
# ///

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional, Set, Tuple, Dict, Any
import chardet

@dataclass
class ColorRule:
    """Defines a color pattern detection rule"""
    id: str
    category: str
    pattern: str
    description: str
    priority: int
    context_required: bool = False
    file_extensions: List[str] = field(default_factory=list)
    validation_func: Optional[Any] = None
    
    compiled_pattern: re.Pattern = field(init=False)  # Add compiled_pattern field like glyphscan
    
    def __post_init__(self):
        """Compile regex pattern on initialization"""
        # Keep regex for backward compatibility, add compiled_pattern for consistency
        self.regex = re.compile(self.pattern, re.IGNORECASE if not self.pattern.startswith('(?i)') else 0)
        self.compiled_pattern = self.regex  # Alias for consistency with glyphscan

@dataclass
class ColorMatch:
    """Represents a detected color match"""
    file: str
    line: int
    col: int
    offset: int
    end_offset: int
    id: str
    category: str
    match: str  # Renamed from match_text to align with glyphscan
    context_before: str = ""  # Split context into before/after like glyphscan
    context_after: str = ""
    confidence: str = "high"  # high/medium/low
    rgb_value: Optional[Tuple[int, int, int]] = None
    alpha_value: Optional[float] = None

class ColorScanner:
    def __init__(self, context_chars: int = 50, group: bool = False):
        self.rules: List[ColorRule] = []
        self.context_chars = context_chars
        self.group = group
        self._init_rules()
        
    def _init_rules(self):
        """Initialize all color detection rules in priority order"""
        
        # Milestone M02: Hex Color Detection
        self.rules.extend([
            ColorRule(
                id="color.hex.hash8",
                category="hex",
                pattern=r'#([0-9a-f]{8})(?![0-9a-f])',
                description="8-digit hex color with alpha #RRGGBBAA",
                priority=100,
                validation_func=self._validate_hex8
            ),
            ColorRule(
                id="color.hex.hash6",
                category="hex",
                pattern=r'#([0-9a-f]{6})(?![0-9a-f])',
                description="6-digit hex color #RRGGBB",
                priority=101,
                validation_func=self._validate_hex6
            ),
            ColorRule(
                id="color.hex.hash4",
                category="hex",
                pattern=r'#([0-9a-f]{4})(?![0-9a-f])',
                description="4-digit hex color with alpha #RGBA",
                priority=102,
                validation_func=self._validate_hex4
            ),
            ColorRule(
                id="color.hex.hash3",
                category="hex",
                pattern=r'#([0-9a-f]{3})(?![0-9a-f])',
                description="3-digit hex color #RGB",
                priority=103,
                validation_func=self._validate_hex3
            ),
        ])
        
        # Milestone M03: Numeric Hex Literals
        self.rules.extend([
            ColorRule(
                id="color.numeric.hex32",
                category="numeric",
                pattern=r'\b0x([0-9A-Fa-f]{2})[_]?([0-9A-Fa-f]{2})[_]?([0-9A-Fa-f]{2})[_]?([0-9A-Fa-f]{2})\b',
                description="32-bit hex literal 0xAARRGGBB",
                priority=110,
                validation_func=self._validate_hex32
            ),
            ColorRule(
                id="color.numeric.hex24",
                category="numeric",
                pattern=r'\b0x([0-9A-Fa-f]{2})[_]?([0-9A-Fa-f]{2})[_]?([0-9A-Fa-f]{2})\b',
                description="24-bit hex literal 0xRRGGBB",
                priority=111,
                validation_func=self._validate_hex24
            ),
            ColorRule(
                id="color.numeric.hex16",
                category="numeric",
                pattern=r'\b0x([0-9A-Fa-f]{3,4})\b',
                description="16-bit packed RGB",
                priority=112,
                context_required=True,
                validation_func=self._validate_hex16
            ),
            ColorRule(
                id="color.expr.bitpack",
                category="expression",
                pattern=r'(?:\()?([0-9A-Fa-fx]+)\s*<<\s*(24|16)\s*\|?\s*(?:\))?\s*\|?\s*(?:\()?([0-9A-Fa-fx]+)\s*<<\s*(16|8)\s*\|?\s*(?:\))?\s*\|?\s*(?:\()?([0-9A-Fa-fx]+)',
                description="Bit-packing color expression",
                priority=120,
                validation_func=self._validate_bitpack
            ),
        ])
        
        # Milestone M04: CSS Color Functions
        self.rules.extend([
            ColorRule(
                id="color.func.rgb",
                category="css-function",
                pattern=r'\brgba?\s*\(\s*([^)]+)\)',
                description="CSS rgb()/rgba() function",
                priority=130,
                validation_func=self._validate_rgb_func
            ),
            ColorRule(
                id="color.func.hsl",
                category="css-function",
                pattern=r'\bhsla?\s*\(\s*([^)]+)\)',
                description="CSS hsl()/hsla() function",
                priority=131,
                validation_func=self._validate_hsl_func
            ),
            ColorRule(
                id="color.func.modern",
                category="css-function",
                pattern=r'\b(?:hwb|lab|lch|oklab|oklch|color)\s*\(\s*([^)]+)\)',
                description="Modern CSS color functions",
                priority=132,
                validation_func=self._validate_modern_func
            ),
        ])
        
        # Milestone M06: Structured Colors
        self.rules.extend([
            ColorRule(
                id="color.struct.array",
                category="structure",
                pattern=r'\[\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)\s*(?:,\s*(\d+(?:\.\d+)?))?\s*\]',
                description="RGB/RGBA array",
                priority=150,
                context_required=True,
                validation_func=self._validate_array
            ),
            ColorRule(
                id="color.struct.tuple",
                category="structure",
                pattern=r'(?<![a-zA-Z_])\(\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)\s*(?:,\s*(\d+(?:\.\d+)?))?\s*\)',
                description="RGB/RGBA tuple",
                priority=151,
                validation_func=self._validate_tuple
            ),
            ColorRule(
                id="color.struct.object",
                category="structure",
                pattern=r'\{\s*["\']?(?:r|red)["\']?\s*:\s*(\d+(?:\.\d+)?)\s*,\s*["\']?(?:g|green)["\']?\s*:\s*(\d+(?:\.\d+)?)\s*,\s*["\']?(?:b|blue)["\']?\s*:\s*(\d+(?:\.\d+)?)\s*(?:,\s*["\']?(?:a|alpha)["\']?\s*:\s*(\d+(?:\.\d+)?))?\s*\}',
                description="Object notation {r:, g:, b:}",
                priority=152,
                validation_func=self._validate_object
            ),
        ])
        
        # Milestone M07: Language-Specific Patterns
        self.rules.extend([
            ColorRule(
                id="js.canvas",
                category="javascript",
                pattern=r'(?:fillStyle|strokeStyle)\s*=\s*(["\']?)([^"\';\\n]+)\\1',
                description="Canvas fill/stroke style",
                priority=50,
                file_extensions=['.js', '.jsx', '.ts', '.tsx', '.mjs', '.cjs']
            ),
            ColorRule(
                id="js.tinycolor",
                category="javascript",
                pattern=r'\btinycolor\s*\(\s*([^)]+)\)',
                description="tinycolor() function",
                priority=50,
                file_extensions=['.js', '.jsx', '.ts', '.tsx', '.mjs', '.cjs']
            ),
            ColorRule(
                id="js.chroma",
                category="javascript",
                pattern=r'\bchroma(?:\.\w+)?\s*\(\s*([^)]+)\)',
                description="chroma.js color",
                priority=50,
                file_extensions=['.js', '.jsx', '.ts', '.tsx', '.mjs', '.cjs']
            ),
            ColorRule(
                id="js.d3",
                category="javascript",
                pattern=r'\bd3\.(?:color|rgb|hsl|lab|hcl)\s*\(\s*([^)]+)\)',
                description="d3.js color",
                priority=50,
                file_extensions=['.js', '.jsx', '.ts', '.tsx', '.mjs', '.cjs']
            ),
            ColorRule(
                id="py.matplotlib",
                category="python",
                pattern=r'(?:color|c)\s*=\s*["\']([rgbcmykw])["\']',
                description="Matplotlib single-letter color",
                priority=51,
                file_extensions=['.py', '.pyw', '.pyi'],
                context_required=True
            ),
            ColorRule(
                id="py.tab",
                category="python",
                pattern=r'["\']tab:([a-z]+)["\']',
                description="Matplotlib tab color",
                priority=51,
                file_extensions=['.py', '.pyw', '.pyi']
            ),
            ColorRule(
                id="py.xkcd",
                category="python",
                pattern=r'["\']xkcd:([a-z][a-z ]+[a-z])["\']',
                description="XKCD color name",
                priority=51,
                file_extensions=['.py', '.pyw', '.pyi']
            ),
            ColorRule(
                id="py.cycle",
                category="python",
                pattern=r'["\']C([0-9])["\']',
                description="Matplotlib color cycle",
                priority=51,
                file_extensions=['.py', '.pyw', '.pyi']
            ),
            ColorRule(
                id="rs.color32",
                category="rust",
                pattern=r'\bColor32::from_rgba?\w*\s*\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)(?:\s*,\s*(\d+))?\s*\)',
                description="Rust Color32",
                priority=52,
                file_extensions=['.rs']
            ),
            ColorRule(
                id="rs.srgb",
                category="rust",
                pattern=r'\bSrgba?(?:::<\w+>)?::new\s*\(\s*([^)]+)\)',
                description="Rust Srgb color",
                priority=52,
                file_extensions=['.rs']
            ),
            ColorRule(
                id="rs.rgba",
                category="rust",
                pattern=r'\bRgba\s*\(\s*\[\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\]\s*\)',
                description="Rust Rgba array",
                priority=52,
                file_extensions=['.rs']
            ),
        ])
        
        # Milestone M08: Terminal/ANSI SGR
        self.rules.extend([
            ColorRule(
                id="sgr.24bit",
                category="terminal",
                pattern=r'(?:\\x1[Bb]|\\033|\\u001[Bb]|\x1b)\[(?:38|48);2;(\d{1,3});(\d{1,3});(\d{1,3})m',
                description="24-bit ANSI color",
                priority=60,
                validation_func=self._validate_sgr_24bit
            ),
            ColorRule(
                id="sgr.8bit",
                category="terminal",
                pattern=r'(?:\\x1[Bb]|\\033|\\u001[Bb]|\x1b)\[(?:38|48);5;(\d{1,3})m',
                description="256-color ANSI",
                priority=61,
                validation_func=self._validate_sgr_8bit
            ),
            ColorRule(
                id="sgr.4bit",
                category="terminal",
                pattern=r'(?:\\x1[Bb]|\\033|\\u001[Bb]|\x1b)\[((?:3|4|9|10)[0-7])m',
                description="16-color ANSI",
                priority=62,
                validation_func=self._validate_sgr_4bit
            ),
        ])
        
        # Milestone M05: Named Colors with Context
        css_colors = (
            'aliceblue|antiquewhite|aqua|aquamarine|azure|beige|bisque|black|'
            'blanchedalmond|blue|blueviolet|brown|burlywood|cadetblue|chartreuse|'
            'chocolate|coral|cornflowerblue|cornsilk|crimson|cyan|darkblue|darkcyan|'
            'darkgoldenrod|darkgray|darkgrey|darkgreen|darkkhaki|darkmagenta|'
            'darkolivegreen|darkorange|darkorchid|darkred|darksalmon|darkseagreen|'
            'darkslateblue|darkslategray|darkslategrey|darkturquoise|darkviolet|'
            'deeppink|deepskyblue|dimgray|dimgrey|dodgerblue|firebrick|floralwhite|'
            'forestgreen|fuchsia|gainsboro|ghostwhite|gold|goldenrod|gray|grey|green|'
            'greenyellow|honeydew|hotpink|indianred|indigo|ivory|khaki|lavender|'
            'lavenderblush|lawngreen|lemonchiffon|lightblue|lightcoral|lightcyan|'
            'lightgoldenrodyellow|lightgray|lightgrey|lightgreen|lightpink|lightsalmon|'
            'lightseagreen|lightskyblue|lightslategray|lightslategrey|lightsteelblue|'
            'lightyellow|lime|limegreen|linen|magenta|maroon|mediumaquamarine|'
            'mediumblue|mediumorchid|mediumpurple|mediumseagreen|mediumslateblue|'
            'mediumspringgreen|mediumturquoise|mediumvioletred|midnightblue|mintcream|'
            'mistyrose|moccasin|navajowhite|navy|oldlace|olive|olivedrab|orange|'
            'orangered|orchid|palegoldenrod|palegreen|paleturquoise|palevioletred|'
            'papayawhip|peachpuff|peru|pink|plum|powderblue|purple|red|rosybrown|'
            'royalblue|saddlebrown|salmon|sandybrown|seagreen|seashell|sienna|silver|'
            'skyblue|slateblue|slategray|slategrey|snow|springgreen|steelblue|tan|'
            'teal|thistle|tomato|turquoise|violet|wheat|white|whitesmoke|yellow|'
            'yellowgreen|transparent|currentcolor'
        )
        
        system_colors = (
            'Canvas|CanvasText|LinkText|VisitedText|ActiveText|ButtonFace|ButtonText|'
            'ButtonBorder|Field|FieldText|Highlight|HighlightText|SelectedItem|'
            'SelectedItemText|Mark|MarkText|GrayText|AccentColor|AccentColorText'
        )
        
        self.rules.extend([
            ColorRule(
                id="color.keyword.css",
                category="css-keyword",
                pattern=rf'(?:["\'`]|:\s*|=\s*)\s*({css_colors})\b',
                description="CSS named color",
                priority=200,
                context_required=True
            ),
            ColorRule(
                id="color.keyword.system",
                category="css-keyword",
                pattern=rf'(?:["\'`]|:\s*|=\s*)\s*({system_colors})\b',
                description="CSS system color",
                priority=201,
                context_required=True
            ),
        ])
        
        # Milestone M09: Heuristic Patterns
        self.rules.extend([
            ColorRule(
                id="color.numeric.decimal",
                category="heuristic",
                pattern=r'(?:color|col|fg|bg|fill|stroke|tint)\w*\s*[:=]\s*(\d{7,10})\b',
                description="Decimal color with context",
                priority=300,
                context_required=True,
                validation_func=self._validate_decimal_color
            ),
            ColorRule(
                id="json.color",
                category="json",
                pattern=r'"(?:color|background|fill|stroke|tint|fg|bg)"\s*:\s*("[^"]+"|(?:\[[^\]]+\])|(?:\{[^}]+\}))',
                description="Color in JSON context",
                priority=301,
                file_extensions=['.json']
            ),
        ])
        
        # Sort rules by priority
        self.rules.sort(key=lambda r: r.priority)
    
    def _validate_hex8(self, match, text, context=""):
        """Validate 8-digit hex color #RRGGBBAA"""
        hex_str = match.group(1)
        r = int(hex_str[0:2], 16)
        g = int(hex_str[2:4], 16)
        b = int(hex_str[4:6], 16)
        a = int(hex_str[6:8], 16) / 255.0
        return {"rgb": (r, g, b), "alpha": a, "confidence": "high"}
    
    def _validate_hex6(self, match, text, context=""):
        """Validate 6-digit hex color #RRGGBB"""
        hex_str = match.group(1)
        r = int(hex_str[0:2], 16)
        g = int(hex_str[2:4], 16)
        b = int(hex_str[4:6], 16)
        return {"rgb": (r, g, b), "confidence": "high"}
    
    def _validate_hex4(self, match, text, context=""):
        """Validate 4-digit hex color #RGBA"""
        hex_str = match.group(1)
        r = int(hex_str[0] * 2, 16)
        g = int(hex_str[1] * 2, 16)
        b = int(hex_str[2] * 2, 16)
        a = int(hex_str[3] * 2, 16) / 255.0
        return {"rgb": (r, g, b), "alpha": a, "confidence": "high"}
    
    def _validate_hex3(self, match, text, context=""):
        """Validate 3-digit hex color #RGB"""
        hex_str = match.group(1)
        r = int(hex_str[0] * 2, 16)
        g = int(hex_str[1] * 2, 16)
        b = int(hex_str[2] * 2, 16)
        return {"rgb": (r, g, b), "confidence": "high"}
    
    def _validate_hex32(self, match, text, context=""):
        """Validate 32-bit hex literal 0xAARRGGBB"""
        a = int(match.group(1), 16) / 255.0
        r = int(match.group(2), 16)
        g = int(match.group(3), 16)
        b = int(match.group(4), 16)
        return {"rgb": (r, g, b), "alpha": a, "confidence": "high"}
    
    def _validate_hex24(self, match, text, context=""):
        """Validate 24-bit hex literal 0xRRGGBB"""
        r = int(match.group(1), 16)
        g = int(match.group(2), 16)
        b = int(match.group(3), 16)
        return {"rgb": (r, g, b), "confidence": "high"}
    
    def _validate_hex16(self, match, text, context=""):
        """Validate 16-bit packed RGB - requires context"""
        if any(kw in context.lower() for kw in ['rgb565', 'rgb555', 'color', 'pixel']):
            return {"confidence": "medium"}
        return None
    
    def _validate_bitpack(self, match, text, context=""):
        """Validate bit-packing expression"""
        shift1 = int(match.group(2))
        shift2 = int(match.group(4))
        if (shift1 == 24 and shift2 == 16) or (shift1 == 16 and shift2 == 8):
            return {"confidence": "medium"}
        return None
    
    def _validate_rgb_func(self, match, text, context=""):
        """Validate CSS rgb()/rgba() function"""
        args = match.group(1)
        # Parse different RGB syntax variations
        parts = re.split(r'[,/\s]+', args.strip())
        if len(parts) >= 3:
            try:
                # Handle percentage or numeric values
                values = []
                for i in range(3):
                    val = parts[i].strip().rstrip('%')
                    if parts[i].endswith('%'):
                        values.append(int(float(val) * 2.55))
                    else:
                        values.append(int(float(val)))
                
                # Validate ranges
                if all(0 <= v <= 255 for v in values):
                    rgb = tuple(values)
                    alpha = None
                    if len(parts) >= 4:
                        alpha = float(parts[3].strip().rstrip('%'))
                        if parts[3].endswith('%'):
                            alpha /= 100
                    return {"rgb": rgb, "alpha": alpha, "confidence": "high"}
            except:
                pass
        return None
    
    def _validate_hsl_func(self, match, text, context=""):
        """Validate CSS hsl()/hsla() function"""
        # Basic validation - would need HSL to RGB conversion for full validation
        return {"confidence": "high"}
    
    def _validate_modern_func(self, match, text, context=""):
        """Validate modern CSS color functions"""
        return {"confidence": "high"}
    
    def _validate_array(self, match, text, context=""):
        """Validate RGB/RGBA array"""
        try:
            r = float(match.group(1))
            g = float(match.group(2))
            b = float(match.group(3))
            a = float(match.group(4)) if match.group(4) else None
            
            # Check if values are in valid ranges
            if all(v <= 1.0 for v in [r, g, b] if v is not None):
                # Float values 0.0-1.0
                rgb = (int(r * 255), int(g * 255), int(b * 255))
                confidence = "high"
            elif all(v <= 255 for v in [r, g, b]):
                # Integer values 0-255
                rgb = (int(r), int(g), int(b))
                confidence = "high"
            else:
                return None
            
            # Need context for arrays
            if any(kw in context.lower() for kw in ['color', 'rgb', 'rgba', 'pixel']):
                return {"rgb": rgb, "alpha": a, "confidence": confidence}
            return {"rgb": rgb, "alpha": a, "confidence": "low"}
        except:
            return None
    
    def _validate_tuple(self, match, text, context=""):
        """Validate RGB/RGBA tuple"""
        try:
            r = float(match.group(1))
            g = float(match.group(2))
            b = float(match.group(3))
            a = float(match.group(4)) if match.group(4) else None
            
            # Check if values are in valid ranges
            if all(v <= 1.0 for v in [r, g, b] if v is not None):
                # Float values 0.0-1.0
                rgb = (int(r * 255), int(g * 255), int(b * 255))
            elif all(v <= 255 for v in [r, g, b]):
                # Integer values 0-255
                rgb = (int(r), int(g), int(b))
            else:
                return None
            
            return {"rgb": rgb, "alpha": a, "confidence": "medium"}
        except:
            return None
    
    def _validate_object(self, match, text, context=""):
        """Validate object notation {r:, g:, b:}"""
        try:
            r = float(match.group(1))
            g = float(match.group(2))
            b = float(match.group(3))
            a = float(match.group(4)) if match.group(4) else None
            
            # Check if values are in valid ranges
            if all(v <= 1.0 for v in [r, g, b] if v is not None):
                # Float values 0.0-1.0
                rgb = (int(r * 255), int(g * 255), int(b * 255))
            elif all(v <= 255 for v in [r, g, b]):
                # Integer values 0-255
                rgb = (int(r), int(g), int(b))
            else:
                return None
            
            return {"rgb": rgb, "alpha": a, "confidence": "high"}
        except:
            return None
    
    def _validate_sgr_24bit(self, match, text, context=""):
        """Validate 24-bit ANSI color"""
        r = int(match.group(1))
        g = int(match.group(2))
        b = int(match.group(3))
        if all(0 <= v <= 255 for v in [r, g, b]):
            return {"rgb": (r, g, b), "confidence": "high"}
        return None
    
    def _validate_sgr_8bit(self, match, text, context=""):
        """Validate 256-color ANSI"""
        index = int(match.group(1))
        if 0 <= index <= 255:
            # Would need palette lookup table for actual RGB values
            return {"confidence": "high"}
        return None
    
    def _validate_sgr_4bit(self, match, text, context=""):
        """Validate 16-color ANSI"""
        code = match.group(1)
        # Would need color table for actual RGB values
        return {"confidence": "high"}
    
    def _validate_decimal_color(self, match, text, context=""):
        """Validate decimal color value"""
        try:
            value = int(match.group(1))
            if value <= 0xFFFFFF:
                # 24-bit RGB
                r = (value >> 16) & 0xFF
                g = (value >> 8) & 0xFF
                b = value & 0xFF
                return {"rgb": (r, g, b), "confidence": "medium"}
            elif value <= 0xFFFFFFFF:
                # 32-bit ARGB
                a = ((value >> 24) & 0xFF) / 255.0
                r = (value >> 16) & 0xFF
                g = (value >> 8) & 0xFF
                b = value & 0xFF
                return {"rgb": (r, g, b), "alpha": a, "confidence": "medium"}
        except:
            pass
        return None
    
    def detect_encoding(self, file_path: Path) -> str:
        """Detect file encoding using chardet."""
        with open(file_path, 'rb') as f:
            raw_data = f.read()
            
            # First try to decode as UTF-8
            try:
                raw_data.decode('utf-8')
                return 'utf-8'
            except UnicodeDecodeError:
                pass
            
            # Then try ASCII
            try:
                raw_data.decode('ascii')
                return 'ascii'
            except UnicodeDecodeError:
                pass
            
            # Fall back to chardet for other encodings
            result = chardet.detect(raw_data)
            encoding = result.get('encoding')
            
            if encoding:
                return encoding.lower()
            
            # Final fallback
            return 'utf-8'
    
    def extract_context(self, content: str, match_start: int, match_end: int) -> Tuple[str, str]:
        """Extract context before and after the match."""
        context_before_start = max(0, match_start - self.context_chars)
        context_after_end = min(len(content), match_end + self.context_chars)
        
        context_before = content[context_before_start:match_start]
        context_after = content[match_end:context_after_end]
        
        return context_before, context_after
    
    def scan_file(self, filepath: Path, context_lines: int = 1, context_chars: Optional[int] = None, 
                  categories: Optional[List[str]] = None) -> List[ColorMatch]:
        """Scan a file for color patterns"""
        if not filepath.exists():
            return []
        
        # Use provided context_chars or default from init
        if context_chars is not None:
            old_context_chars = self.context_chars
            self.context_chars = context_chars
        
        # Detect encoding
        encoding = self.detect_encoding(filepath)
        
        try:
            with open(filepath, 'r', encoding=encoding) as f:
                content = f.read()
        except UnicodeDecodeError:
            # If decoding fails, try with error handling
            with open(filepath, 'r', encoding=encoding, errors='replace') as f:
                content = f.read()
        except:
            return []
        
        lines = content.splitlines()
        matches = []
        matched_regions = set()  # Track (start, end) offsets to prevent duplicates
        
        # Get file extension
        file_ext = filepath.suffix.lower()
        
        # Process rules by priority
        for rule in self.rules:
            # Check file extension filter
            if rule.file_extensions and file_ext not in rule.file_extensions:
                continue
            
            # Check category filter
            if categories and rule.category not in categories:
                continue
            
            # Find all matches for this rule
            for match in rule.regex.finditer(content):
                start_offset = match.start()
                end_offset = match.end()
                
                # Check for overlap with already matched regions
                overlaps = False
                for existing_start, existing_end in matched_regions:
                    if not (end_offset <= existing_start or start_offset >= existing_end):
                        overlaps = True
                        break
                
                if overlaps:
                    continue
                
                # Get line and column
                line_num = content[:start_offset].count('\n') + 1
                line_start = content.rfind('\n', 0, start_offset) + 1
                col_num = start_offset - line_start + 1
                
                # Extract context using the new method
                context_before, context_after = self.extract_context(
                    content, start_offset, end_offset
                )
                # Still keep full context for validation
                context_start = max(0, start_offset - 50)
                context_end = min(len(content), end_offset + 50)
                context = content[context_start:context_end]
                
                # Validate match if validation function exists
                validation_result = None
                if rule.validation_func:
                    validation_result = rule.validation_func(match, content, context)
                    if validation_result is None:
                        continue  # Skip invalid matches
                
                # Create match object
                color_match = ColorMatch(
                    file=str(filepath),
                    line=line_num,
                    col=col_num,
                    offset=start_offset,
                    end_offset=end_offset,
                    id=rule.id,
                    category=rule.category,
                    match=match.group(0),
                    context_before=context_before,
                    context_after=context_after,
                    confidence=validation_result.get("confidence", "high") if validation_result else "high"
                )
                
                # Add RGB values if available
                if validation_result:
                    if "rgb" in validation_result:
                        color_match.rgb_value = validation_result["rgb"]
                    if "alpha" in validation_result:
                        color_match.alpha_value = validation_result["alpha"]
                
                matches.append(color_match)
                matched_regions.add((start_offset, end_offset))
        
        # Restore original context_chars if it was changed
        if context_chars is not None:
            self.context_chars = old_context_chars
        
        # Apply grouping if enabled
        if self.group:
            matches = self.merge_adjacent_matches(matches)
        
        return matches
    
    def merge_adjacent_matches(self, matches: List[ColorMatch]) -> List[ColorMatch]:
        """Merge adjacent matches of the same type"""
        if not matches:
            return []
        
        # Sort by file, then offset
        matches.sort(key=lambda m: (m.file, m.offset))
        
        merged = []
        current = matches[0]
        
        for next_match in matches[1:]:
            # Check if matches are adjacent and same type
            if (current.file == next_match.file and
                current.id == next_match.id and
                current.end_offset == next_match.offset):
                # Merge matches
                current.end_offset = next_match.end_offset
                current.match += next_match.match
            else:
                merged.append(current)
                current = next_match
        
        merged.append(current)
        return merged
    
    def format_text_output(self, matches: List[ColorMatch]) -> str:
        """Format matches as text output"""
        output = []
        for match in matches:
            # Escape newlines in context for display
            context_before = match.context_before.replace('\n', '\\n')
            context_after = match.context_after.replace('\n', '\\n')
            match_display = match.match.replace('\n', '\\n')
            
            # Add ellipsis if context was truncated
            if len(match.context_before) == self.context_chars:
                context_before = '…' + context_before
            if len(match.context_after) == self.context_chars:
                context_after = context_after + '…'
            
            # Add RGB/alpha values if present
            rgb_str = ""
            if match.rgb_value:
                rgb_str = f" RGB{match.rgb_value}"
            alpha_str = ""
            if match.alpha_value is not None:
                alpha_str = f" A={match.alpha_value:.2f}"
            
            output.append(
                f"{match.file}:{match.line}:{match.col} [{match.category}] "
                f"{context_before}⟨{match_display}⟩{context_after}{rgb_str}{alpha_str}"
            )
        return "\n".join(output)
    
    def format_json_output(self, matches: List[ColorMatch]) -> str:
        """Format matches as JSON output"""
        data = []
        for match in matches:
            item = {
                "file": match.file,
                "line": match.line,
                "column": match.col,
                "offset": match.offset,
                "end_offset": match.end_offset,
                "id": match.id,
                "category": match.category,
                "match": match.match,
                "confidence": match.confidence
            }
            if match.rgb_value:
                item["rgb"] = list(match.rgb_value)
            if match.alpha_value is not None:
                item["alpha"] = match.alpha_value
            if match.context_before:
                item["context_before"] = match.context_before
            if match.context_after:
                item["context_after"] = match.context_after
            data.append(item)
        
        return json.dumps(data, indent=2)

def main():
    parser = argparse.ArgumentParser(
        description="Color Scanner - Detect and extract color values from source code files",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
DESCRIPTION:
  colorscan detects various color formats in source code including hex colors,
  RGB/HSL functions, named colors, terminal escape codes, and language-specific
  color patterns. It uses a priority-based system to avoid duplicate matches
  and provides both human-readable and JSON output formats.

SUPPORTED COLOR FORMATS:
  Hex Colors:        #RGB, #RRGGBB, #RGBA, #RRGGBBAA
  Numeric Literals:  0xRRGGBB, 0xAARRGGBB (with underscores)
  CSS Functions:     rgb(), rgba(), hsl(), hsla(), lab(), oklch(), color()
  CSS Keywords:      140+ named colors (red, blue, etc.), system colors
  Structures:        [R,G,B], (R,G,B), {r:R, g:G, b:B}
  Terminal/ANSI:     24-bit, 256-color, and 16-color escape sequences
  Language-Specific: JavaScript (Canvas, tinycolor, chroma, d3)
                     Python (matplotlib, XKCD colors)
                     Rust (Color32, Srgb, Rgba)

CATEGORIES:
  hex            - Hexadecimal color codes (#RGB, #RRGGBB, etc.)
  numeric        - Numeric hex literals (0xFF0000, etc.)
  css-function   - CSS color functions (rgb, hsl, etc.)
  css-keyword    - CSS named colors and system colors
  structure      - Arrays, tuples, and objects containing colors
  terminal       - ANSI/SGR escape sequences
  javascript     - JavaScript-specific color libraries
  python         - Python-specific color patterns
  rust           - Rust-specific color types
  expression     - Bit-packing expressions
  heuristic      - Context-based detection (lower confidence)
  json           - Colors in JSON files

EXAMPLES:
  %(prog)s file.css                           # Scan a single CSS file
  %(prog)s src/                               # Scan all files in directory
  %(prog)s . --format json                    # Output as JSON
  %(prog)s *.js --categories hex numeric      # Find only hex and numeric colors
  %(prog)s file.py --context-chars 100        # Show more context
  %(prog)s src/ --categories terminal         # Find only ANSI escape sequences
  %(prog)s index.html --format json > colors.json  # Save results to file

OUTPUT FORMAT:
  Text (default):  file:line:col [category] ...context...⟨match⟩...context... RGB(r,g,b) A=alpha
  JSON:            Structured data with file, position, RGB values, and metadata
  
  Text format shows: ...context...⟨detected_color⟩...context...
  Grouped mode combines adjacent color matches of the same type

ENCODING DETECTION:
  The tool automatically detects file encoding using:
  1. UTF-8 detection (most common)
  2. ASCII detection (pure ASCII files)
  3. Chardet library for other encodings
  4. Fallback with error replacement for problematic files

NOTES:
  - Colors are processed by priority to prevent duplicate matches
  - Language-specific patterns only apply to matching file extensions
  - Context validation is used for heuristic patterns to reduce false positives
  - RGB values are extracted and displayed when possible
  - Exit code 0 if no matches found, 1 if matches found
  - Context is shown with ellipsis (…) when truncated
  - Newlines in matches are displayed as \\n for clarity
  - Use --group to reduce noise from adjacent color definitions
        """
    )
    
    parser.add_argument(
        "files",
        nargs="+",
        help="Files or directories to scan for color patterns"
    )
    
    parser.add_argument(
        "-f", "--format",
        choices=["text", "json"],
        default="text",
        help="Output format: 'text' for human-readable (default) or 'json' for structured data"
    )
    
    parser.add_argument(
        "-c", "--context-chars",
        type=int,
        default=50,
        metavar="N",
        help="Number of context characters to include around matches (default: 50)"
    )
    
    parser.add_argument(
        "-l", "--context-lines",
        type=int,
        default=1,
        metavar="N",
        help="Number of context lines to include in output (default: 1)"
    )
    
    parser.add_argument(
        "-g", "--group",
        action="store_true",
        help="Group adjacent color matches of the same type"
    )
    
    parser.add_argument(
        "--categories",
        nargs="+",
        metavar="CAT",
        help="Filter results by category (see CATEGORIES section for list)"
    )
    
    parser.add_argument(
        "-v", "--version",
        action="version",
        version="%(prog)s 0.3.0"
    )
    
    args = parser.parse_args()
    
    scanner = ColorScanner(
        context_chars=args.context_chars,
        group=args.group
    )
    all_matches = []
    
    # Process each input file/directory
    for file_path in args.files:
        path = Path(file_path)
        
        if path.is_dir():
            # Recursively scan directory
            for file in path.rglob("*"):
                if file.is_file():
                    matches = scanner.scan_file(
                        file,
                        context_lines=args.context_lines,
                        context_chars=args.context_chars,
                        categories=args.categories
                    )
                    all_matches.extend(matches)
        elif path.is_file():
            matches = scanner.scan_file(
                path,
                context_lines=args.context_lines,
                context_chars=args.context_chars,
                categories=args.categories
            )
            all_matches.extend(matches)
        else:
            print(f"Warning: {file_path} not found", file=sys.stderr)
    
    # Note: merging is now done inside scan_file if --group is enabled
    
    # Output results
    if args.format == "json":
        print(scanner.format_json_output(all_matches))
    else:
        output = scanner.format_text_output(all_matches)
        if output:
            print(output)
    
    # Exit with status based on whether matches were found
    sys.exit(0 if not all_matches else 1)

if __name__ == "__main__":
    main()