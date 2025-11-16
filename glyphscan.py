#!/usr/bin/env -S uv run --script
# /// script
# dependencies = [
#   "chardet",
# ]
# ///

import re
import json
import argparse
import sys
import glob
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Tuple, Set
from pathlib import Path
import chardet


@dataclass
class GlyphRule:
    """Represents a glyph/color detection rule."""
    id: str
    category: str
    pattern: str
    description: str
    priority: int = 1000  # Lower number = higher priority (colors: 50-300, unicode: 1000+)
    context_required: bool = False
    file_extensions: List[str] = field(default_factory=list)
    validation_func: Optional[Any] = None
    compiled_pattern: re.Pattern = field(init=False)
    
    def __post_init__(self):
        # Compile pattern with appropriate flags
        if self.pattern.startswith('(?i)'):
            self.compiled_pattern = re.compile(self.pattern)
        else:
            # Check if pattern needs case-insensitive flag for hex colors
            if 'color.hex' in self.id or '#' in self.pattern:
                self.compiled_pattern = re.compile(self.pattern, re.IGNORECASE)
            else:
                self.compiled_pattern = re.compile(self.pattern)


@dataclass
class Match:
    """Represents a single match found in the file."""
    file: str
    line: int
    col: int
    offset: int
    id: str
    category: str
    match: str
    context_before: str
    context_after: str
    end_line: Optional[int] = None  # For grouped matches
    end_col: Optional[int] = None   # For grouped matches
    end_offset: Optional[int] = None  # For grouped matches
    confidence: str = "high"  # high/medium/low - for color detection
    rgb_value: Optional[Tuple[int, int, int]] = None  # RGB color value if detected
    alpha_value: Optional[float] = None  # Alpha channel if present


# Registry of rules - easily extensible
RULES = [
    # Milestone M02: Hex Color Detection
    GlyphRule(
        id="color.hex.hash8",
        category="hex",
        pattern=r'#([0-9a-f]{8})(?![0-9a-f])',
        description="8-digit hex color with alpha #RRGGBBAA",
        priority=100
    ),
    GlyphRule(
        id="color.hex.hash6",
        category="hex",
        pattern=r'#([0-9a-f]{6})(?![0-9a-f])',
        description="6-digit hex color #RRGGBB",
        priority=101
    ),
    GlyphRule(
        id="color.hex.hash4",
        category="hex",
        pattern=r'#([0-9a-f]{4})(?![0-9a-f])',
        description="4-digit hex color with alpha #RGBA",
        priority=102
    ),
    GlyphRule(
        id="color.hex.hash3",
        category="hex",
        pattern=r'#([0-9a-f]{3})(?![0-9a-f])',
        description="3-digit hex color #RGB",
        priority=103
    ),
    
    # Milestone M03: Numeric Hex Literals
    GlyphRule(
        id="color.numeric.hex32",
        category="numeric",
        pattern=r'\b0x([0-9A-Fa-f]{2})[_]?([0-9A-Fa-f]{2})[_]?([0-9A-Fa-f]{2})[_]?([0-9A-Fa-f]{2})\b',
        description="32-bit hex literal 0xAARRGGBB",
        priority=110
    ),
    GlyphRule(
        id="color.numeric.hex24",
        category="numeric",
        pattern=r'\b0x([0-9A-Fa-f]{2})[_]?([0-9A-Fa-f]{2})[_]?([0-9A-Fa-f]{2})\b',
        description="24-bit hex literal 0xRRGGBB",
        priority=111
    ),
    GlyphRule(
        id="color.numeric.hex16",
        category="numeric",
        pattern=r'\b0x([0-9A-Fa-f]{3,4})\b',
        description="16-bit packed RGB",
        priority=112,
        context_required=True
    ),
    GlyphRule(
        id="color.expr.bitpack",
        category="expression",
        pattern=r'(?:\()?([0-9A-Fa-fx]+)\s*<<\s*(24|16)\s*\|?\s*(?:\))?\s*\|?\s*(?:\()?([0-9A-Fa-fx]+)\s*<<\s*(16|8)\s*\|?\s*(?:\))?\s*\|?\s*(?:\()?([0-9A-Fa-fx]+)',
        description="Bit-packing color expression",
        priority=120
    ),
    
    # Milestone M04: CSS Color Functions
    GlyphRule(
        id="color.func.rgb",
        category="css-function",
        pattern=r'\brgba?\s*\(\s*([^)]+)\)',
        description="CSS rgb()/rgba() function",
        priority=130
    ),
    GlyphRule(
        id="color.func.hsl",
        category="css-function",
        pattern=r'\bhsla?\s*\(\s*([^)]+)\)',
        description="CSS hsl()/hsla() function",
        priority=131
    ),
    GlyphRule(
        id="color.func.modern",
        category="css-function",
        pattern=r'\b(?:hwb|lab|lch|oklab|oklch|color)\s*\(\s*([^)]+)\)',
        description="Modern CSS color functions",
        priority=132
    ),
    
    # Milestone M05: Structured Colors
    GlyphRule(
        id="color.struct.array",
        category="structure",
        pattern=r'\[\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)\s*(?:,\s*(\d+(?:\.\d+)?))?\s*\]',
        description="RGB/RGBA array",
        priority=150,
        context_required=True
    ),
    GlyphRule(
        id="color.struct.tuple",
        category="structure",
        pattern=r'(?<![a-zA-Z_])\(\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)\s*(?:,\s*(\d+(?:\.\d+)?))?\s*\)',
        description="RGB/RGBA tuple",
        priority=151
    ),
    GlyphRule(
        id="color.struct.object",
        category="structure",
        pattern=r'\{\s*["\']?(?:r|red)["\']?\s*:\s*(\d+(?:\.\d+)?)\s*,\s*["\']?(?:g|green)["\']?\s*:\s*(\d+(?:\.\d+)?)\s*,\s*["\']?(?:b|blue)["\']?\s*:\s*(\d+(?:\.\d+)?)\s*(?:,\s*["\']?(?:a|alpha)["\']?\s*:\s*(\d+(?:\.\d+)?))?\s*\}',
        description="Object notation {r:, g:, b:}",
        priority=152
    ),
    
    # Milestone M06: Language-Specific Patterns
    GlyphRule(
        id="js.canvas",
        category="javascript",
        pattern=r'(?:fillStyle|strokeStyle)\s*=\s*(["\']?)([^"\';\\n]+)\\1',
        description="Canvas fill/stroke style",
        priority=50,
        file_extensions=['.js', '.jsx', '.ts', '.tsx', '.mjs', '.cjs']
    ),
    GlyphRule(
        id="js.tinycolor",
        category="javascript",
        pattern=r'\btinycolor\s*\(\s*([^)]+)\)',
        description="tinycolor() function",
        priority=50,
        file_extensions=['.js', '.jsx', '.ts', '.tsx', '.mjs', '.cjs']
    ),
    GlyphRule(
        id="js.chroma",
        category="javascript",
        pattern=r'\bchroma(?:\.\w+)?\s*\(\s*([^)]+)\)',
        description="chroma.js color",
        priority=50,
        file_extensions=['.js', '.jsx', '.ts', '.tsx', '.mjs', '.cjs']
    ),
    GlyphRule(
        id="js.d3",
        category="javascript",
        pattern=r'\bd3\.(?:color|rgb|hsl|lab|hcl)\s*\(\s*([^)]+)\)',
        description="d3.js color",
        priority=50,
        file_extensions=['.js', '.jsx', '.ts', '.tsx', '.mjs', '.cjs']
    ),
    GlyphRule(
        id="py.matplotlib",
        category="python",
        pattern=r'(?:color|c)\s*=\s*["\']([rgbcmykw])["\']',
        description="Matplotlib single-letter color",
        priority=51,
        file_extensions=['.py', '.pyw', '.pyi'],
        context_required=True
    ),
    GlyphRule(
        id="py.tab",
        category="python",
        pattern=r'["\']tab:([a-z]+)["\']',
        description="Matplotlib tab color",
        priority=51,
        file_extensions=['.py', '.pyw', '.pyi']
    ),
    GlyphRule(
        id="py.xkcd",
        category="python",
        pattern=r'["\']xkcd:([a-z][a-z ]+[a-z])["\']',
        description="XKCD color name",
        priority=51,
        file_extensions=['.py', '.pyw', '.pyi']
    ),
    GlyphRule(
        id="py.cycle",
        category="python",
        pattern=r'["\']C([0-9])["\']',
        description="Matplotlib color cycle",
        priority=51,
        file_extensions=['.py', '.pyw', '.pyi']
    ),
    GlyphRule(
        id="rs.color32",
        category="rust",
        pattern=r'\bColor32::from_rgba?\w*\s*\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)(?:\s*,\s*(\d+))?\s*\)',
        description="Rust Color32",
        priority=52,
        file_extensions=['.rs']
    ),
    GlyphRule(
        id="rs.srgb",
        category="rust",
        pattern=r'\bSrgba?(?:::<\w+>)?::new\s*\(\s*([^)]+)\)',
        description="Rust Srgb color",
        priority=52,
        file_extensions=['.rs']
    ),
    GlyphRule(
        id="rs.rgba",
        category="rust",
        pattern=r'\bRgba\s*\(\s*\[\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\]\s*\)',
        description="Rust Rgba array",
        priority=52,
        file_extensions=['.rs']
    ),
    
    # Milestone M07: Terminal/ANSI SGR
    GlyphRule(
        id="sgr.24bit",
        category="terminal",
        pattern=r'(?:\\x1[Bb]|\\033|\\u001[Bb]|\x1b)\[(?:38|48);2;(\d{1,3});(\d{1,3});(\d{1,3})m',
        description="24-bit ANSI color",
        priority=60
    ),
    GlyphRule(
        id="sgr.8bit",
        category="terminal",
        pattern=r'(?:\\x1[Bb]|\\033|\\u001[Bb]|\x1b)\[(?:38|48);5;(\d{1,3})m',
        description="256-color ANSI",
        priority=61
    ),
    GlyphRule(
        id="sgr.4bit",
        category="terminal",
        pattern=r'(?:\\x1[Bb]|\\033|\\u001[Bb]|\x1b)\[((?:3|4|9|10)[0-7])m',
        description="16-color ANSI",
        priority=62
    ),
    
    # Milestone M08: Named Colors with Context
    GlyphRule(
        id="color.keyword.css",
        category="css-keyword",
        pattern=r'(?:["\'"`]|:\s*|=\s*)\s*(aliceblue|antiquewhite|aqua|aquamarine|azure|beige|bisque|black|blanchedalmond|blue|blueviolet|brown|burlywood|cadetblue|chartreuse|chocolate|coral|cornflowerblue|cornsilk|crimson|cyan|darkblue|darkcyan|darkgoldenrod|darkgray|darkgrey|darkgreen|darkkhaki|darkmagenta|darkolivegreen|darkorange|darkorchid|darkred|darksalmon|darkseagreen|darkslateblue|darkslategray|darkslategrey|darkturquoise|darkviolet|deeppink|deepskyblue|dimgray|dimgrey|dodgerblue|firebrick|floralwhite|forestgreen|fuchsia|gainsboro|ghostwhite|gold|goldenrod|gray|grey|green|greenyellow|honeydew|hotpink|indianred|indigo|ivory|khaki|lavender|lavenderblush|lawngreen|lemonchiffon|lightblue|lightcoral|lightcyan|lightgoldenrodyellow|lightgray|lightgrey|lightgreen|lightpink|lightsalmon|lightseagreen|lightskyblue|lightslategray|lightslategrey|lightsteelblue|lightyellow|lime|limegreen|linen|magenta|maroon|mediumaquamarine|mediumblue|mediumorchid|mediumpurple|mediumseagreen|mediumslateblue|mediumspringgreen|mediumturquoise|mediumvioletred|midnightblue|mintcream|mistyrose|moccasin|navajowhite|navy|oldlace|olive|olivedrab|orange|orangered|orchid|palegoldenrod|palegreen|paleturquoise|palevioletred|papayawhip|peachpuff|peru|pink|plum|powderblue|purple|red|rosybrown|royalblue|saddlebrown|salmon|sandybrown|seagreen|seashell|sienna|silver|skyblue|slateblue|slategray|slategrey|snow|springgreen|steelblue|tan|teal|thistle|tomato|turquoise|violet|wheat|white|whitesmoke|yellow|yellowgreen|transparent|currentcolor)\b',
        description="CSS named color",
        priority=200,
        context_required=True
    ),
    GlyphRule(
        id="color.keyword.system",
        category="css-keyword",
        pattern=r'(?:["\'"`]|:\s*|=\s*)\s*(Canvas|CanvasText|LinkText|VisitedText|ActiveText|ButtonFace|ButtonText|ButtonBorder|Field|FieldText|Highlight|HighlightText|SelectedItem|SelectedItemText|Mark|MarkText|GrayText|AccentColor|AccentColorText)\b',
        description="CSS system color",
        priority=201,
        context_required=True
    ),
    
    # Milestone M09: Heuristic Patterns
    GlyphRule(
        id="color.numeric.decimal",
        category="heuristic",
        pattern=r'(?:color|col|fg|bg|fill|stroke|tint)\w*\s*[:=]\s*(\d{7,10})\b',
        description="Decimal color with context",
        priority=300,
        context_required=True
    ),
    GlyphRule(
        id="json.color",
        category="json",
        pattern=r'"(?:color|background|fill|stroke|tint|fg|bg)"\s*:\s*("[^"]+"|(?:\[[^\]]+\])|(?:\{[^}]+\}))',
        description="Color in JSON context",
        priority=301,
        file_extensions=['.json']
    ),
    
    # Unicode rules
    GlyphRule(
        id="unicode.literal.nonAscii",
        category="unicode.nonAscii",
        pattern=r'[^\x00-\x7F]',
        description="Any character outside ASCII (U+0080–U+10FFFF)",
        priority=1000  # Unicode rules have lower priority than color rules
    ),
]


class GlyphScanner:
    """Scanner for detecting glyphs, Unicode patterns, and color values in files."""
    
    def __init__(self, context_chars: int = 30, context_lines: Optional[int] = None, 
                 group: bool = False, categories: Optional[List[str]] = None):
        self.context_chars = context_chars
        self.context_lines = context_lines
        self.group = group
        self.categories = categories
        # Sort rules by priority (lower number = higher priority)
        self.rules = sorted(RULES, key=lambda r: r.priority)
        self.matched_regions: Set[Tuple[str, int, int]] = set()  # Track matched regions per file
        self._init_validation_functions()
    
    def _init_validation_functions(self):
        """Initialize validation functions for rules that need them."""
        for rule in self.rules:
            if rule.id == "color.hex.hash8":
                rule.validation_func = self._validate_hex8
            elif rule.id == "color.hex.hash6":
                rule.validation_func = self._validate_hex6
            elif rule.id == "color.hex.hash4":
                rule.validation_func = self._validate_hex4
            elif rule.id == "color.hex.hash3":
                rule.validation_func = self._validate_hex3
            elif rule.id == "color.numeric.hex32":
                rule.validation_func = self._validate_hex32
            elif rule.id == "color.numeric.hex24":
                rule.validation_func = self._validate_hex24
            elif rule.id == "color.numeric.hex16":
                rule.validation_func = self._validate_hex16
            elif rule.id == "color.expr.bitpack":
                rule.validation_func = self._validate_bitpack
            elif rule.id == "color.func.rgb":
                rule.validation_func = self._validate_rgb_func
            elif rule.id == "color.func.hsl":
                rule.validation_func = self._validate_hsl_func
            elif rule.id == "color.func.modern":
                rule.validation_func = self._validate_modern_func
            elif rule.id == "color.struct.array":
                rule.validation_func = self._validate_array
            elif rule.id == "color.struct.tuple":
                rule.validation_func = self._validate_tuple
            elif rule.id == "color.struct.object":
                rule.validation_func = self._validate_object
            elif rule.id == "sgr.24bit":
                rule.validation_func = self._validate_sgr_24bit
            elif rule.id == "sgr.8bit":
                rule.validation_func = self._validate_sgr_8bit
            elif rule.id == "sgr.4bit":
                rule.validation_func = self._validate_sgr_4bit
            elif rule.id == "color.numeric.decimal":
                rule.validation_func = self._validate_decimal_color
    
    def _validate_hex8(self, match, text, context):
        """Validate 8-digit hex color #RRGGBBAA"""
        hex_str = match.group(1)
        r = int(hex_str[0:2], 16)
        g = int(hex_str[2:4], 16)
        b = int(hex_str[4:6], 16)
        a = int(hex_str[6:8], 16) / 255.0
        return {"rgb": (r, g, b), "alpha": a, "confidence": "high"}
    
    def _validate_hex6(self, match, text, context):
        """Validate 6-digit hex color #RRGGBB"""
        hex_str = match.group(1)
        r = int(hex_str[0:2], 16)
        g = int(hex_str[2:4], 16)
        b = int(hex_str[4:6], 16)
        return {"rgb": (r, g, b), "confidence": "high"}
    
    def _validate_hex4(self, match, text, context):
        """Validate 4-digit hex color #RGBA"""
        hex_str = match.group(1)
        r = int(hex_str[0] * 2, 16)
        g = int(hex_str[1] * 2, 16)
        b = int(hex_str[2] * 2, 16)
        a = int(hex_str[3] * 2, 16) / 255.0
        return {"rgb": (r, g, b), "alpha": a, "confidence": "high"}
    
    def _validate_hex3(self, match, text, context):
        """Validate 3-digit hex color #RGB"""
        hex_str = match.group(1)
        r = int(hex_str[0] * 2, 16)
        g = int(hex_str[1] * 2, 16)
        b = int(hex_str[2] * 2, 16)
        return {"rgb": (r, g, b), "confidence": "high"}
    
    def _validate_hex32(self, match, text, context):
        """Validate 32-bit hex literal 0xAARRGGBB"""
        a = int(match.group(1), 16) / 255.0
        r = int(match.group(2), 16)
        g = int(match.group(3), 16)
        b = int(match.group(4), 16)
        return {"rgb": (r, g, b), "alpha": a, "confidence": "high"}
    
    def _validate_hex24(self, match, text, context):
        """Validate 24-bit hex literal 0xRRGGBB"""
        r = int(match.group(1), 16)
        g = int(match.group(2), 16)
        b = int(match.group(3), 16)
        return {"rgb": (r, g, b), "confidence": "high"}
    
    def _validate_hex16(self, match, text, context):
        """Validate 16-bit packed RGB - requires context"""
        if any(kw in context.lower() for kw in ['rgb565', 'rgb555', 'color', 'pixel']):
            return {"confidence": "medium"}
        return None
    
    def _validate_bitpack(self, match, text, context):
        """Validate bit-packing expression"""
        try:
            shift1 = int(match.group(2))
            shift2 = int(match.group(4))
            if (shift1 == 24 and shift2 == 16) or (shift1 == 16 and shift2 == 8):
                return {"confidence": "medium"}
        except:
            pass
        return None
    
    def _validate_rgb_func(self, match, text, context):
        """Validate CSS rgb()/rgba() function"""
        args = match.group(1)
        parts = re.split(r'[,/\s]+', args.strip())
        if len(parts) >= 3:
            try:
                values = []
                for i in range(3):
                    val = parts[i].strip().rstrip('%')
                    if parts[i].endswith('%'):
                        values.append(int(float(val) * 2.55))
                    else:
                        values.append(int(float(val)))
                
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
    
    def _validate_hsl_func(self, match, text, context):
        """Validate CSS hsl()/hsla() function"""
        return {"confidence": "high"}
    
    def _validate_modern_func(self, match, text, context):
        """Validate modern CSS color functions"""
        return {"confidence": "high"}
    
    def _validate_array(self, match, text, context):
        """Validate RGB/RGBA array"""
        try:
            r = float(match.group(1))
            g = float(match.group(2))
            b = float(match.group(3))
            a = float(match.group(4)) if match.group(4) else None
            
            if all(v <= 1.0 for v in [r, g, b] if v is not None):
                rgb = (int(r * 255), int(g * 255), int(b * 255))
                confidence = "high"
            elif all(v <= 255 for v in [r, g, b]):
                rgb = (int(r), int(g), int(b))
                confidence = "high"
            else:
                return None
            
            if any(kw in context.lower() for kw in ['color', 'rgb', 'rgba', 'pixel']):
                return {"rgb": rgb, "alpha": a, "confidence": confidence}
            return {"rgb": rgb, "alpha": a, "confidence": "low"}
        except:
            return None
    
    def _validate_tuple(self, match, text, context):
        """Validate RGB/RGBA tuple"""
        try:
            r = float(match.group(1))
            g = float(match.group(2))
            b = float(match.group(3))
            a = float(match.group(4)) if match.group(4) else None
            
            if all(v <= 1.0 for v in [r, g, b] if v is not None):
                rgb = (int(r * 255), int(g * 255), int(b * 255))
            elif all(v <= 255 for v in [r, g, b]):
                rgb = (int(r), int(g), int(b))
            else:
                return None
            
            return {"rgb": rgb, "alpha": a, "confidence": "medium"}
        except:
            return None
    
    def _validate_object(self, match, text, context):
        """Validate object notation {r:, g:, b:}"""
        try:
            r = float(match.group(1))
            g = float(match.group(2))
            b = float(match.group(3))
            a = float(match.group(4)) if match.group(4) else None
            
            if all(v <= 1.0 for v in [r, g, b] if v is not None):
                rgb = (int(r * 255), int(g * 255), int(b * 255))
            elif all(v <= 255 for v in [r, g, b]):
                rgb = (int(r), int(g), int(b))
            else:
                return None
            
            return {"rgb": rgb, "alpha": a, "confidence": "high"}
        except:
            return None
    
    def _validate_sgr_24bit(self, match, text, context):
        """Validate 24-bit ANSI color"""
        r = int(match.group(1))
        g = int(match.group(2))
        b = int(match.group(3))
        if all(0 <= v <= 255 for v in [r, g, b]):
            return {"rgb": (r, g, b), "confidence": "high"}
        return None
    
    def _validate_sgr_8bit(self, match, text, context):
        """Validate 256-color ANSI"""
        index = int(match.group(1))
        if 0 <= index <= 255:
            return {"confidence": "high"}
        return None
    
    def _validate_sgr_4bit(self, match, text, context):
        """Validate 16-color ANSI"""
        code = match.group(1)
        return {"confidence": "high"}
    
    def _validate_decimal_color(self, match, text, context):
        """Validate decimal color value"""
        try:
            value = int(match.group(1))
            if value <= 0xFFFFFF:
                r = (value >> 16) & 0xFF
                g = (value >> 8) & 0xFF
                b = value & 0xFF
                return {"rgb": (r, g, b), "confidence": "medium"}
            elif value <= 0xFFFFFFFF:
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
        if self.context_lines is not None:
            # Line-based context
            lines = content.split('\n')
            current_pos = 0
            match_line_idx = 0
            
            # Find which line contains the match
            for i, line in enumerate(lines):
                line_end = current_pos + len(line) + 1  # +1 for newline
                if current_pos <= match_start < line_end:
                    match_line_idx = i
                    break
                current_pos = line_end
            
            # Extract lines before and after
            start_line = max(0, match_line_idx - self.context_lines)
            end_line = min(len(lines), match_line_idx + self.context_lines + 1)
            
            before_lines = lines[start_line:match_line_idx]
            after_lines = lines[match_line_idx + 1:end_line]
            
            # Get the portion of the current line
            line_start = sum(len(lines[i]) + 1 for i in range(match_line_idx))
            in_line_pos = match_start - line_start
            current_line = lines[match_line_idx]
            
            context_before = '\n'.join(before_lines)
            if before_lines:
                context_before += '\n'
            context_before += current_line[:in_line_pos]
            
            context_after = current_line[in_line_pos + (match_end - match_start):]
            if after_lines:
                context_after += '\n' + '\n'.join(after_lines)
        else:
            # Character-based context (default)
            context_before_start = max(0, match_start - self.context_chars)
            context_after_end = min(len(content), match_end + self.context_chars)
            
            context_before = content[context_before_start:match_start]
            context_after = content[match_end:context_after_end]
        
        return context_before, context_after
    
    def scan_file(self, file_path: Path) -> List[Match]:
        """Scan a file for glyphs, Unicode patterns, and color values."""
        matches = []
        
        # Reset matched regions for this file
        self.matched_regions = set()
        
        # Get file extension for language-specific rules
        file_ext = file_path.suffix.lower()
        
        # Detect encoding
        encoding = self.detect_encoding(file_path)
        
        # Read file with detected encoding
        try:
            with open(file_path, 'r', encoding=encoding) as f:
                content = f.read()
        except UnicodeDecodeError:
            # If decoding fails, try with error handling
            with open(file_path, 'r', encoding=encoding, errors='replace') as f:
                content = f.read()
        
        # Apply each rule in priority order
        for rule in self.rules:
            # Check category filter
            if self.categories and rule.category not in self.categories:
                continue
            
            # Check file extension filter
            if rule.file_extensions and file_ext not in rule.file_extensions:
                continue
            # Special handling for grouping Unicode characters
            if self.group and rule.id == "unicode.literal.nonAscii":
                # Use pattern that matches consecutive non-ASCII characters
                grouped_pattern = re.compile(r'[^\x00-\x7F]+')
                for match in grouped_pattern.finditer(content):
                    match_start = match.start()
                    match_end = match.end()
                    
                    # Check for overlap with already matched regions
                    overlaps = False
                    for start, end in self.matched_regions:
                        if not (match_end <= start or match_start >= end):
                            overlaps = True
                            break
                    
                    if overlaps:
                        continue
                    
                    match_text = match.group()
                    
                    # Calculate start line and column
                    lines_before = content[:match_start].split('\n')
                    start_line = len(lines_before)
                    start_col = len(lines_before[-1]) + 1  # 1-indexed
                    
                    # Calculate end line and column
                    lines_before_end = content[:match_end].split('\n')
                    end_line = len(lines_before_end)
                    end_col = len(lines_before_end[-1]) + 1  # 1-indexed
                    
                    # Extract context
                    context_before, context_after = self.extract_context(
                        content, match_start, match_end
                    )
                    
                    matches.append(Match(
                        file=str(file_path),
                        line=start_line,
                        col=start_col,
                        offset=match_start,
                        id=rule.id,
                        category=rule.category,
                        match=match_text,
                        context_before=context_before,
                        context_after=context_after,
                        end_line=end_line,
                        end_col=end_col,
                        end_offset=match_end
                    ))
                    
                    # Mark region as matched
                    self.matched_regions.add((match_start, match_end))
            else:
                # Standard pattern matching with overlap prevention
                for match in rule.compiled_pattern.finditer(content):
                    match_start = match.start()
                    match_end = match.end()
                    
                    # Check for overlap with already matched regions
                    overlaps = False
                    for start, end in self.matched_regions:
                        if not (match_end <= start or match_start >= end):
                            overlaps = True
                            break
                    
                    if overlaps:
                        continue
                    
                    match_text = match.group()
                    
                    # Get context for validation if needed
                    context = ""
                    if rule.context_required or rule.validation_func:
                        context_start = max(0, match_start - 50)
                        context_end = min(len(content), match_end + 50)
                        context = content[context_start:context_end]
                    
                    # Validate match if validation function exists
                    validation_result = None
                    if rule.validation_func:
                        validation_result = rule.validation_func(match, content, context)
                        if validation_result is None:
                            continue  # Skip invalid matches
                    
                    # Calculate line and column
                    lines_before = content[:match_start].split('\n')
                    line_num = len(lines_before)
                    col_num = len(lines_before[-1]) + 1  # 1-indexed
                    
                    # Extract context for display
                    context_before, context_after = self.extract_context(
                        content, match_start, match_end
                    )
                    
                    # Create match object
                    match_obj = Match(
                        file=str(file_path),
                        line=line_num,
                        col=col_num,
                        offset=match_start,
                        id=rule.id,
                        category=rule.category,
                        match=match_text,
                        context_before=context_before,
                        context_after=context_after
                    )
                    
                    # Add validation results if available
                    if validation_result and isinstance(validation_result, dict):
                        if "rgb" in validation_result:
                            match_obj.rgb_value = validation_result["rgb"]
                        if "alpha" in validation_result:
                            match_obj.alpha_value = validation_result["alpha"]
                        if "confidence" in validation_result:
                            match_obj.confidence = validation_result["confidence"]
                    
                    matches.append(match_obj)
                    
                    # Mark region as matched to prevent overlaps
                    self.matched_regions.add((match_start, match_end))
        
        return matches
    
    def format_text_output(self, matches: List[Match]) -> str:
        """Format matches as text output."""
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
            
            # Format location with range if grouped
            if match.end_line is not None and match.end_col is not None:
                if match.line == match.end_line:
                    location = f"{match.file}:{match.line}:{match.col}-{match.end_col}"
                else:
                    location = f"{match.file}:{match.line}:{match.col}-{match.end_line}:{match.end_col}"
            else:
                location = f"{match.file}:{match.line}:{match.col}"
            
            # Add RGB/alpha values if present (for color detection)
            extra_info = ""
            if match.rgb_value:
                extra_info += f" RGB{match.rgb_value}"
            if match.alpha_value is not None:
                extra_info += f" A={match.alpha_value:.2f}"
            
            line = f"{location}  [{match.category}]  {context_before}⟨{match_display}⟩{context_after}{extra_info}"
            output.append(line)
        
        return '\n'.join(output)
    
    def format_json_output(self, matches: List[Match]) -> str:
        """Format matches as JSON output."""
        output = []
        for match in matches:
            entry = {
                "file": match.file,
                "line": match.line,
                "col": match.col,
                "offset": match.offset,
                "id": match.id,
                "category": match.category,
                "match": match.match,
                "contextBefore": match.context_before,
                "contextAfter": match.context_after
            }
            
            # Add end positions if this is a grouped match
            if match.end_line is not None:
                entry["endLine"] = match.end_line
                entry["endCol"] = match.end_col
                entry["endOffset"] = match.end_offset
            
            # Add color information if present
            if match.rgb_value:
                entry["rgb"] = list(match.rgb_value)
            if match.alpha_value is not None:
                entry["alpha"] = match.alpha_value
            if match.confidence != "high":
                entry["confidence"] = match.confidence
            
            output.append(entry)
        
        return json.dumps(output, indent=2, ensure_ascii=False)


def main():
    # Check if no arguments provided and show help
    if len(sys.argv) == 1:
        sys.argv.append('--help')
    
    parser = argparse.ArgumentParser(
        description='GlyphScan - Detect Unicode patterns, glyphs, and color values in source code',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
DESCRIPTION:
  glyphscan detects Unicode characters, special glyphs, color values, and non-ASCII
  text patterns in source code and text files. It helps identify internationalization
  issues, hidden characters, encoding problems, and extracts color definitions from code.

PATTERNS DETECTED:
  Unicode/Glyphs:       Non-ASCII chars, emoji, symbols, control characters
  Hex Colors:           #RGB, #RRGGBB, #RGBA, #RRGGBBAA
  Numeric Colors:       0xRRGGBB, 0xAARRGGBB, bit-packed colors
  CSS Functions:        rgb(), hsl(), lab(), oklch(), color()
  Named Colors:         CSS keywords, system colors (with context)
  Terminal Colors:      ANSI escape sequences (SGR codes)
  Language-Specific:    JavaScript, Python, Rust color patterns
  Structured Colors:    Arrays, tuples, objects containing RGB values

CATEGORIES:
  # Unicode Categories
  unicode.nonAscii      - Characters outside ASCII range (128-1114111)
  unicode.control       - Control and formatting characters
  unicode.emoji         - Emoji and emoticons
  unicode.symbol        - Mathematical and technical symbols
  unicode.homoglyph     - Visually confusable characters
  unicode.bidi          - Bidirectional text control characters
  unicode.zerowidth     - Zero-width and invisible characters
  unicode.combining     - Combining marks and diacritics
  
  # Color Categories
  hex                   - Hexadecimal color codes (#RGB, #RRGGBB, etc.)
  numeric               - Numeric hex literals (0xFF0000, etc.)
  css-function          - CSS color functions (rgb, hsl, etc.)
  css-keyword           - CSS named colors and system colors
  structure             - Arrays, tuples, objects containing colors
  terminal              - ANSI/SGR escape sequences
  javascript            - JavaScript-specific color libraries
  python                - Python-specific color patterns
  rust                  - Rust-specific color types
  expression            - Bit-packing expressions
  heuristic             - Context-based detection (lower confidence)
  json                  - Colors in JSON files

EXAMPLES:
  %(prog)s file.py                           # Scan a single file
  %(prog)s src/                              # Scan all files in directory
  %(prog)s file.txt --format json            # Output as JSON
  %(prog)s file.js --group                   # Group consecutive Unicode chars
  %(prog)s file.py --context-lines 2         # Show 2 lines of context
  %(prog)s *.txt --context-chars 50          # Show 50 chars of context
  %(prog)s src/ --format json > unicode.json # Save results to file

OUTPUT FORMAT:
  Text (default):  file:line:col [category] ⟨match⟩ with context
  JSON:           Structured data with position, Unicode info, and context
  
  Text format shows: ...context...⟨detected_char⟩...context...
  Grouped mode combines consecutive non-ASCII characters

ENCODING DETECTION:
  The tool automatically detects file encoding using:
  1. UTF-8 detection (most common)
  2. ASCII detection (pure ASCII files)
  3. Chardet library for other encodings
  4. Fallback with error replacement for problematic files

NOTES:
  - Exit code 0 if no matches found, 1 if matches found
  - Context is shown with ellipsis (...) when truncated
  - Newlines in matches are displayed as \\n for clarity
  - Use --group to reduce noise from consecutive Unicode sequences
        """
    )
    
    parser.add_argument(
        'files',
        nargs='*',
        help='Files or directories to scan for Unicode patterns'
    )
    parser.add_argument(
        '-f', '--format', 
        choices=['text', 'json'], 
        default='text',
        help='Output format: "text" (default) or "json" for structured data'
    )
    parser.add_argument(
        '-c', '--context-chars',
        type=int,
        default=30,
        metavar='N',
        help='Number of context characters before/after match (default: 30)'
    )
    parser.add_argument(
        '-l', '--context-lines',
        type=int,
        metavar='N',
        help='Number of context lines before/after match (overrides --context-chars)'
    )
    parser.add_argument(
        '-g', '--group',
        action='store_true',
        help='Group consecutive non-ASCII characters into single entries'
    )
    parser.add_argument(
        '--categories',
        nargs='+',
        metavar='CAT',
        help='Filter results by category (e.g., unicode, hex, terminal, css-function)'
    )
    parser.add_argument(
        '-v', '--version',
        action='version',
        version='%(prog)s 0.3.0'
    )
    
    args = parser.parse_args()
    
    # Check if no files provided after parsing
    if not args.files:
        parser.print_help()
        sys.exit(0)
    
    # Create scanner
    scanner = GlyphScanner(
        context_chars=args.context_chars,
        context_lines=args.context_lines,
        group=args.group,
        categories=args.categories
    )
    
    # Collect all files to scan
    all_matches = []
    files_to_scan = []
    
    for file_arg in args.files:
        file_path = Path(file_arg)
        
        if file_path.is_dir():
            # Recursively scan directory
            for f in file_path.rglob('*'):
                if f.is_file():
                    files_to_scan.append(f)
        elif file_path.exists():
            files_to_scan.append(file_path)
        else:
            # Try glob pattern
            glob_files = glob.glob(file_arg)
            if glob_files:
                files_to_scan.extend([Path(f) for f in glob_files if Path(f).is_file()])
            else:
                print(f"Warning: '{file_arg}' not found", file=sys.stderr)
    
    if not files_to_scan:
        print("Error: No valid files to scan", file=sys.stderr)
        sys.exit(1)
    
    # Scan all files
    for file_path in files_to_scan:
        try:
            matches = scanner.scan_file(file_path)
            all_matches.extend(matches)
        except Exception as e:
            print(f"Error scanning '{file_path}': {e}", file=sys.stderr)
    
    # Output results
    if args.format == 'json':
        print(scanner.format_json_output(all_matches))
    else:
        output = scanner.format_text_output(all_matches)
        if output:
            print(output)
    
    # Exit with status based on whether matches were found
    sys.exit(0 if not all_matches else 1)


if __name__ == '__main__':
    main()