# Color Detection Implementation Task List (Corrected)

**IMPORTANT**: Only features explicitly listed in this task list will be implemented. No additional features or enhancements beyond what is documented here.

**Key Principles:**
- Process patterns in priority order (most specific → least specific)
- Use longest match first for overlapping patterns
- Track matched regions to prevent duplicates
- Validate context for heuristic patterns
- No features outside this task list

**Legend:**
- `[x]` Completed
- `[-]` In Progress
- `[ ]` Not Started

---

## [ ] Milestone M01: Foundation & Architecture (v0.2.0)
**Goal**: Set up color scanner with deduplication and priority system

### Tasks:
- [ ] M01-T01: Create colorscan.py script with UV shebang
  - **Definition**: Create new Python script file with UV shebang and dependencies

- [ ] M01-T02: Define ColorRule dataclass with priority
  - **Definition**: Create dataclass with id, category, pattern, description, priority (int), context_required (bool), file_extensions (list)

- [ ] M01-T03: Create ColorMatch dataclass with validation
  - **Definition**: Create dataclass with file, line, col, offset, end_offset, id, category, match text, context, confidence (high/medium/low)

- [ ] M01-T04: Implement match deduplication system
  - **Definition**: Track matched character ranges, skip overlapping regions, merge adjacent matches

- [ ] M01-T05: Implement rule registry with priority sorting
  - **Definition**: RULES list sorted by priority, process in order

- [ ] M01-T06: Add command-line argument parser
  - **Definition**: Add argparse with file input, --format (text/json), --context-chars, --context-lines, --categories (filter)

- [ ] M01-T07: Implement file scanning with overlap prevention
  - **Definition**: Read file, apply rules by priority, track matched regions, collect non-overlapping matches

### Tests:
- [ ] M01-TS01: Test priority ordering works correctly
- [ ] M01-TS02: Test deduplication prevents overlaps
- [ ] M01-TS03: Test command-line argument parsing

---

## [ ] Milestone M02: Hex Color Detection (v0.2.1)
**Goal**: Implement hex colors with longest-match-first strategy

### Tasks:
- [ ] M02-T01: Hash-prefixed hex colors - 8 digits (color.hex.hash8)
  - **Priority**: 100
  - **Matches**: `#RRGGBBAA` exactly
  - **Pattern**: `r'(?i)#([0-9a-f]{8})(?![0-9a-f])'`
  - **Examples**: `#ff00ffaa`, `#80808080`
  - **Validation**: Must be exactly 8 hex digits

- [ ] M02-T02: Hash-prefixed hex colors - 6 digits (color.hex.hash6)
  - **Priority**: 101
  - **Matches**: `#RRGGBB` exactly
  - **Pattern**: `r'(?i)#([0-9a-f]{6})(?![0-9a-f])'`
  - **Examples**: `#ff00ff`, `#808080`
  - **Validation**: Must be exactly 6 hex digits

- [ ] M02-T03: Hash-prefixed hex colors - 4 digits (color.hex.hash4)
  - **Priority**: 102
  - **Matches**: `#RGBA` exactly
  - **Pattern**: `r'(?i)#([0-9a-f]{4})(?![0-9a-f])'`
  - **Examples**: `#f0fa`, `#8888`
  - **Validation**: Must be exactly 4 hex digits

- [ ] M02-T04: Hash-prefixed hex colors - 3 digits (color.hex.hash3)
  - **Priority**: 103
  - **Matches**: `#RGB` exactly
  - **Pattern**: `r'(?i)#([0-9a-f]{3})(?![0-9a-f])'`
  - **Examples**: `#f0f`, `#888`
  - **Validation**: Must be exactly 3 hex digits

### Tests:
- [ ] M02-TS01: Test #RRGGBBAA doesn't match shorter patterns
- [ ] M02-TS02: Test #RRGGBB doesn't match as #RGB twice
- [ ] M02-TS03: Test boundary detection (no extra hex chars)
- [ ] M02-TS04: Test case insensitivity

---

## [ ] Milestone M03: Numeric Hex Literals (v0.2.2)
**Goal**: Detect 0x-prefixed colors with proper length discrimination

### Tasks:
- [ ] M03-T01: 32-bit hex literals (color.numeric.hex32)
  - **Priority**: 110
  - **Matches**: `0xAARRGGBB` (8 hex digits, underscores allowed)
  - **Pattern**: `r'\b0x([0-9A-Fa-f]{2})[_]?([0-9A-Fa-f]{2})[_]?([0-9A-Fa-f]{2})[_]?([0-9A-Fa-f]{2})\b'`
  - **Examples**: `0x80ff00ff`, `0x80_ff_00_ff`
  - **Validation**: Parse as ARGB, validate alpha presence

- [ ] M03-T02: 24-bit hex literals (color.numeric.hex24)
  - **Priority**: 111
  - **Matches**: `0xRRGGBB` (6 hex digits, underscores allowed)
  - **Pattern**: `r'\b0x([0-9A-Fa-f]{2})[_]?([0-9A-Fa-f]{2})[_]?([0-9A-Fa-f]{2})\b'`
  - **Examples**: `0xff00ff`, `0xff_00_ff`
  - **Validation**: Parse as RGB

- [ ] M03-T03: 16-bit packed RGB (color.numeric.hex16)
  - **Priority**: 112
  - **Matches**: 16-bit color ints (3-4 hex digits)
  - **Pattern**: `r'\b0x([0-9A-Fa-f]{3,4})\b'`
  - **Context**: Requires RGB565/RGB555 context or color variable name
  - **Examples**: `0xF800` (red in RGB565), `0x7E0` (green)
  - **Validation**: Check for RGB565/555 keywords nearby

- [ ] M03-T04: Bit-packing expressions (color.expr.bitpack)
  - **Priority**: 120
  - **Matches**: `(value << 16|24) | (value << 8|16) | value`
  - **Pattern**: `r'(?:\()?([0-9A-Fa-fx]+)\s*<<\s*(24|16)\s*\|?\s*(?:\))?\s*\|?\s*(?:\()?([0-9A-Fa-fx]+)\s*<<\s*(16|8)\s*\|?\s*(?:\))?\s*\|?\s*(?:\()?([0-9A-Fa-fx]+)'`
  - **Examples**: `(r<<16) | (g<<8) | b`, `(a<<24)|(r<<16)|(g<<8)|b`
  - **Validation**: Verify shift amounts match color packing

### Tests:
- [ ] M03-TS01: Test 0x80FFFFFF doesn't match as 0xFFFFFF
- [ ] M03-TS02: Test underscores handled correctly
- [ ] M03-TS03: Test 16-bit requires context
- [ ] M03-TS04: Test bit-packing validation

---

## [ ] Milestone M04: CSS Color Functions (v0.2.3)
**Goal**: Implement CSS function colors with proper validation

### Tasks:
- [ ] M04-T01: rgb()/rgba() functions (color.func.rgb)
  - **Priority**: 130
  - **Matches**: Complete rgb/rgba function calls
  - **Pattern**: `r'(?i)\brgba?\s*\(\s*([^)]+)\)'`
  - **Examples**: `rgb(255, 0, 0)`, `rgba(255 0 0 / 0.5)`, `rgb(100% 0% 0%)`
  - **Validation**: Parse values, check ranges (0-255 or 0-100%), validate syntax

- [ ] M04-T02: hsl()/hsla() functions (color.func.hsl)
  - **Priority**: 131
  - **Matches**: Complete hsl/hsla function calls
  - **Pattern**: `r'(?i)\bhsla?\s*\(\s*([^)]+)\)'`
  - **Examples**: `hsl(120, 100%, 50%)`, `hsl(120deg 100% 50% / 0.25)`
  - **Validation**: Validate hue (0-360), saturation/lightness (0-100%)

- [ ] M04-T03: Modern CSS functions (color.func.modern)
  - **Priority**: 132
  - **Matches**: `hwb()`, `lab()`, `lch()`, `oklab()`, `oklch()`, `color()`
  - **Pattern**: `r'(?i)\b(?:hwb|lab|lch|oklab|oklch|color)\s*\(\s*([^)]+)\)'`
  - **Examples**: `lab(60% 20 40)`, `color(display-p3 0.9 0.1 0.1)`
  - **Validation**: Validate color space and value ranges

### Tests:
- [ ] M04-TS01: Test rgb() with all syntax variations
- [ ] M04-TS02: Test validation catches invalid values
- [ ] M04-TS03: Test modern functions parsed correctly

---

## [ ] Milestone M05: Named Colors with Context (v0.2.4)
**Goal**: Detect named colors only in appropriate contexts

### Tasks:
- [ ] M05-T01: CSS named colors in strings/properties (color.keyword.css)
  - **Priority**: 200
  - **Matches**: 140+ CSS color names
  - **Pattern**: `r'(?i)(?:["\'`]|:\s*|=\s*)\s*(aliceblue|antiquewhite|aqua|...|yellowgreen|transparent|currentcolor)\b'`
  - **Context**: Must be in string or after property assignment
  - **Examples**: `"red"`, `color: blue`, `fill="green"`
  - **Validation**: Use fixed allowlist, check context

- [ ] M05-T02: CSS system colors (color.keyword.system)
  - **Priority**: 201
  - **Matches**: System colors (Canvas, CanvasText, etc.)
  - **Pattern**: `r'(?i)(?:["\'`]|:\s*|=\s*)\s*(Canvas|CanvasText|LinkText|Field|Highlight|...)\b'`
  - **Context**: Must be in string or property context
  - **Examples**: `"CanvasText"`, `color: LinkText`

### Tests:
- [ ] M05-TS01: Test named colors require context
- [ ] M05-TS02: Test doesn't match plain words
- [ ] M05-TS03: Test system colors separate from named

---

## [ ] Milestone M06: Structured Colors with Validation (v0.2.5)
**Goal**: Detect arrays/tuples/objects with color validation

### Tasks:
- [ ] M06-T01: RGB/RGBA arrays with validation (color.struct.array)
  - **Priority**: 150
  - **Matches**: `[r,g,b]` or `[r,g,b,a]` 
  - **Pattern**: `r'\[\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)\s*(?:,\s*(\d+(?:\.\d+)?))?\s*\]'`
  - **Context**: Requires color keyword nearby OR valid RGB ranges
  - **Examples**: `[255,0,255]`, `[0.2, 0.4, 0.6, 0.5]`
  - **Validation**: Check if integers (0-255) or floats (0.0-1.0)

- [ ] M06-T02: RGB/RGBA tuples with validation (color.struct.tuple)
  - **Priority**: 151
  - **Matches**: `(r,g,b)` or `(r,g,b,a)` NOT in function calls
  - **Pattern**: `r'(?<![a-zA-Z_])\(\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)\s*(?:,\s*(\d+(?:\.\d+)?))?\s*\)'`
  - **Context**: Must not be preceded by function name
  - **Examples**: `(255, 128, 0)`, `color = (0.5, 0.5, 0.5)`
  - **Validation**: Check ranges, ensure not function args

- [ ] M06-T03: Object notation colors (color.struct.object)
  - **Priority**: 152
  - **Matches**: `{r:..., g:..., b:...}` with optional alpha
  - **Pattern**: `r'\{\s*["\']?(?:r|red)["\']?\s*:\s*(\d+(?:\.\d+)?)\s*,\s*["\']?(?:g|green)["\']?\s*:\s*(\d+(?:\.\d+)?)\s*,\s*["\']?(?:b|blue)["\']?\s*:\s*(\d+(?:\.\d+)?)\s*(?:,\s*["\']?(?:a|alpha)["\']?\s*:\s*(\d+(?:\.\d+)?))?\s*\}'`
  - **Examples**: `{r:255, g:0, b:0}`, `{"red": 1.0, "green": 0, "blue": 0}`
  - **Validation**: Parse values, check ranges

### Tests:
- [ ] M06-TS01: Test arrays require valid ranges
- [ ] M06-TS02: Test tuples not confused with function args
- [ ] M06-TS03: Test object notation validation

---

## [ ] Milestone M07: Language-Specific Patterns (v0.2.6)
**Goal**: Detect language-specific colors with file extension filtering

### Tasks:
- [ ] M07-T01: JavaScript/TypeScript patterns (js.*)
  - **Priority**: 50
  - **File Extensions**: .js, .jsx, .ts, .tsx, .mjs, .cjs
  - **Patterns**:
    - Canvas: `r'(?:fillStyle|strokeStyle)\s*=\s*(["\']?)([^"\';\n]+)\1'`
    - tinycolor: `r'\btinycolor\s*\(\s*([^)]+)\)'`
    - chroma: `r'\bchroma(?:\.\w+)?\s*\(\s*([^)]+)\)'`
    - d3: `r'\bd3\.(?:color|rgb|hsl|lab|hcl)\s*\(\s*([^)]+)\)'`
  - **Validation**: Parse inner color values

- [ ] M07-T02: Python patterns (py.*)
  - **Priority**: 51
  - **File Extensions**: .py, .pyw, .pyi
  - **Patterns**:
    - Matplotlib context: `r'(?:color|c)\s*=\s*["\']([rgbcmykw])["\']'`
    - Tab colors: `r'["\']tab:([a-z]+)["\']'`
    - XKCD: `r'["\']xkcd:([a-z][a-z ]+[a-z])["\']'`
    - Cycle: `r'["\']C([0-9])["\']'`
  - **Context**: Must be in color parameter context

- [ ] M07-T03: Rust patterns (rs.*)
  - **Priority**: 52
  - **File Extensions**: .rs
  - **Patterns**:
    - Color32: `r'\bColor32::from_rgba?\w*\s*\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)(?:\s*,\s*(\d+))?\s*\)'`
    - Srgb: `r'\bSrgba?(?:::<\w+>)?::new\s*\(\s*([^)]+)\)'`
    - Rgba: `r'\bRgba\s*\(\s*\[\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\]\s*\)'`
  - **Validation**: Check parameter types and ranges

### Tests:
- [ ] M07-TS01: Test file extension filtering works
- [ ] M07-TS02: Test language patterns only in correct files
- [ ] M07-TS03: Test validation for each language

---

## [ ] Milestone M08: Terminal/ANSI SGR (v0.2.7)
**Goal**: Detect terminal color codes with proper sequence matching

### Tasks:
- [ ] M08-T01: Truecolor SGR (sgr.24bit)
  - **Priority**: 60
  - **Matches**: `ESC[38;2;R;G;Bm` or `ESC[48;2;R;G;Bm`
  - **Pattern**: `r'(?:\\x1[Bb]|\\033|\\u001[Bb]|\x1b)\[(?:38|48);2;(\d{1,3});(\d{1,3});(\d{1,3})m'`
  - **Examples**: `\x1b[38;2;128;0;200m`
  - **Validation**: RGB values 0-255

- [ ] M08-T02: 256-color SGR (sgr.8bit)
  - **Priority**: 61
  - **Matches**: `ESC[38;5;nm` or `ESC[48;5;nm`
  - **Pattern**: `r'(?:\\x1[Bb]|\\033|\\u001[Bb]|\x1b)\[(?:38|48);5;(\d{1,3})m'`
  - **Examples**: `\x1b[38;5;202m`
  - **Validation**: Index 0-255, lookup palette RGB

- [ ] M08-T03: Basic 16-color SGR (sgr.4bit)
  - **Priority**: 62
  - **Matches**: `ESC[30-37m`, `ESC[90-97m`, `ESC[40-47m`, `ESC[100-107m`
  - **Pattern**: `r'(?:\\x1[Bb]|\\033|\\u001[Bb]|\x1b)\[((?:3|4|9|10)[0-7])m'`
  - **Examples**: `\x1b[31m` (red), `\x1b[44m` (blue bg)
  - **Validation**: Map to standard 16-color palette

### Tests:
- [ ] M08-TS01: Test escape sequence variations
- [ ] M08-TS02: Test RGB extraction from sequences
- [ ] M08-TS03: Test palette lookups

---

## [ ] Milestone M09: Heuristic Patterns (v0.2.8)
**Goal**: Detect colors with context-based heuristics

### Tasks:
- [ ] M09-T01: Decimal colors with context (color.numeric.decimal)
  - **Priority**: 300
  - **Matches**: Large decimal numbers near color keywords
  - **Pattern**: `r'(?i)(?:color|col|fg|bg|fill|stroke|tint)\w*\s*[:=]\s*(\d{7,10})\b'`
  - **Context**: Must have color keyword
  - **Examples**: `fillColor = 16711680`
  - **Validation**: Check if valid RGB/ARGB range

- [ ] M09-T02: JSON color values (json.color)
  - **Priority**: 301
  - **Matches**: Colors in JSON context
  - **Pattern**: Check for JSON file or JSON-like structure
  - **Context**: .json files or within JSON objects
  - **Examples**: `"color": "#ff00ff"`, `"rgb": [255, 0, 0]`

### Tests:
- [ ] M09-TS01: Test context requirements enforced
- [ ] M09-TS02: Test confidence scoring
- [ ] M09-TS03: Test JSON detection

---

## [ ] Milestone M10: Output & Integration (v0.3.0)
**Goal**: Format output and integrate all components

### Tasks:
- [ ] M10-T01: Implement match merging
  - **Definition**: Merge adjacent matches of same type

- [ ] M10-T02: Add confidence scoring
  - **Definition**: Rate matches as high/medium/low confidence

- [ ] M10-T03: Text output with deduplication
  - **Definition**: Format as `file:line:col [category] match` without duplicates

- [ ] M10-T04: JSON output with metadata
  - **Definition**: Include confidence, RGB values, context

### Tests:
- [ ] M10-TS01: Test no duplicate matches in output
- [ ] M10-TS02: Test confidence scoring accuracy
- [ ] M10-TS03: Test output formatting

---

## Processing Rules:

1. **Priority Order**: Rules processed in ascending priority (lower number = higher priority)
2. **Overlap Prevention**: Once a character range is matched, skip it for lower priority rules
3. **Context Validation**: Heuristic rules (priority ≥ 200) require context validation
4. **File Filtering**: Language-specific rules only apply to matching file extensions
5. **Match Merging**: Adjacent matches of same type are merged into single result

## Implementation Order:
1. M01 - Foundation with deduplication system
2. M02-M03 - Hex patterns (most precise)
3. M08 - Terminal codes (unambiguous)
4. M04 - CSS functions (well-defined)
5. M06 - Structured colors (with validation)
6. M07 - Language-specific (file filtered)
7. M05 - Named colors (context required)
8. M09 - Heuristics (lowest priority)
9. M10 - Output formatting

## Notes:
- Each pattern includes validation logic
- Priority system prevents duplicate matches
- Context requirements reduce false positives
- No features outside this task list will be implemented