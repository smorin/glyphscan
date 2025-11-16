# GlyphScan + ColorScan Merge Milestones

**Goal**: Combine color detection from colorscan.py into glyphscan.py to create a unified tool for detecting Unicode patterns and color values.

**Legend:**
- `[x]` Completed
- `[-]` In Progress
- `[ ]` Not Started

---

## Testing Strategy

**Each milestone requires comprehensive testing after implementation:**

### Test Approach
1. **Unit Tests**: Test individual validation functions for each rule
2. **Integration Tests**: Test rule priority ordering and overlap prevention
3. **End-to-End Tests**: Verify complete scanning with sample files
4. **Regression Tests**: Ensure Unicode detection still works after adding color rules

### Test Files Required
- `test_colors.css` - CSS color samples
- `test_colors.js` - JavaScript color patterns
- `test_colors.py` - Python color patterns
- `test_terminal.txt` - ANSI escape sequences
- `test_unicode.txt` - Unicode patterns (existing functionality)

### Test Command Template
```bash
# Test individual categories
./glyphscan.py test_colors.css --categories hex
./glyphscan.py test_colors.js --categories javascript
./glyphscan.py test_colors.py --categories python

# Test priority ordering (no overlaps should occur)
./glyphscan.py test_colors.css --format json | python -m json.tool

# Test with Unicode + colors together
./glyphscan.py test_unicode.txt test_colors.css

# Verify output formats
./glyphscan.py test_colors.css --format text
./glyphscan.py test_colors.css --format json
```

---

## [x] Milestone M01: Foundation & Architecture (v0.3.0)
**Goal**: Prepare glyphscan.py architecture to support both Unicode and color detection

### Tasks:
- [x] [M01-T01] Rename Rule class to GlyphRule (to unify with color rules)
- [x] [M01-T02] Add priority field to GlyphRule dataclass (default=1000 for Unicode)
- [x] [M01-T03] Add context_required field to GlyphRule (default=False)
- [x] [M01-T04] Add file_extensions field to GlyphRule (default=[])
- [x] [M01-T05] Add validation_func field to GlyphRule (default=None)
- [x] [M01-T06] Add rgb_value and alpha_value fields to Match dataclass
- [x] [M01-T07] Add confidence field to Match dataclass (high/medium/low)
- [x] [M01-T08] Implement priority-based rule processing in scanner
- [x] [M01-T09] Implement overlap prevention (matched regions tracking)
- [x] [M01-T10] Add --categories filter to command-line arguments
- [x] [M01-T11] Update help documentation to include color detection

### Tests:
- [ ] [M01-TS01] Test priority ordering works correctly
- [ ] [M01-TS02] Test overlap prevention for matched regions
- [ ] [M01-TS03] Test category filtering

---

## [x] Milestone M02: Hex Color Rules Migration (v0.3.1)
**Goal**: Add all hex color detection rules (4 rules)

### Tasks:
- [x] [M02-T01] Add color.hex.hash8 rule (#RRGGBBAA, priority 100)
- [x] [M02-T02] Add color.hex.hash6 rule (#RRGGBB, priority 101)
- [x] [M02-T03] Add color.hex.hash4 rule (#RGBA, priority 102)
- [x] [M02-T04] Add color.hex.hash3 rule (#RGB, priority 103)
- [x] [M02-T05] Implement hex validation functions

### Tests:
- [x] [M02-TS01] Test #RRGGBBAA doesn't match shorter patterns
- [x] [M02-TS02] Test #RRGGBB doesn't match as #RGB twice
- [x] [M02-TS03] Test RGB value extraction

---

## [x] Milestone M03: Numeric Hex Literals Migration (v0.3.2)
**Goal**: Add numeric hex literal detection rules (4 rules)

### Tasks:
- [x] [M03-T01] Add color.numeric.hex32 rule (0xAARRGGBB, priority 110)
- [x] [M03-T02] Add color.numeric.hex24 rule (0xRRGGBB, priority 111)
- [x] [M03-T03] Add color.numeric.hex16 rule (0xRGB, priority 112, context required)
- [x] [M03-T04] Add color.expr.bitpack rule (bit shifting, priority 120)
- [x] [M03-T05] Implement numeric validation functions

### Tests:
- [x] [M03-TS01] Test 0x80FFFFFF doesn't match as 0xFFFFFF
- [x] [M03-TS02] Test underscores handled correctly (0xFF_00_FF)
- [x] [M03-TS03] Test 16-bit requires context

---

## [x] Milestone M04: CSS Function Rules Migration (v0.3.3)
**Goal**: Add CSS color function detection rules (3 rules)

### Tasks:
- [x] [M04-T01] Add color.func.rgb rule (rgb/rgba functions, priority 130)
- [x] [M04-T02] Add color.func.hsl rule (hsl/hsla functions, priority 131)
- [x] [M04-T03] Add color.func.modern rule (lab/oklch/etc, priority 132)
- [x] [M04-T04] Implement CSS function validation

### Tests:
- [x] [M04-TS01] Test rgb() with all syntax variations
- [x] [M04-TS02] Test percentage values (rgb(100% 0% 0%))
- [x] [M04-TS03] Test modern functions parsed correctly

---

## [x] Milestone M05: Structured Color Rules Migration (v0.3.4)
**Goal**: Add structured color detection rules (3 rules)

### Tasks:
- [x] [M05-T01] Add color.struct.array rule ([R,G,B], priority 150, context required)
- [x] [M05-T02] Add color.struct.tuple rule ((R,G,B), priority 151)
- [x] [M05-T03] Add color.struct.object rule ({r:R, g:G, b:B}, priority 152)
- [x] [M05-T04] Implement structure validation

### Tests:
- [x] [M05-TS01] Test arrays require valid ranges
- [x] [M05-TS02] Test tuples not confused with function args
- [x] [M05-TS03] Test object notation validation

---

## [x] Milestone M06: Language-Specific Rules Migration (v0.3.5)
**Goal**: Add language-specific color patterns (11 rules)

### JavaScript Tasks (4 rules):
- [x] [M06-T01] Add js.canvas rule (fillStyle/strokeStyle, priority 50)
- [x] [M06-T02] Add js.tinycolor rule (tinycolor(), priority 50)
- [x] [M06-T03] Add js.chroma rule (chroma(), priority 50)
- [x] [M06-T04] Add js.d3 rule (d3.rgb/hsl, priority 50)

### Python Tasks (4 rules):
- [x] [M06-T05] Add py.matplotlib rule (color='r', priority 51)
- [x] [M06-T06] Add py.tab rule ('tab:blue', priority 51)
- [x] [M06-T07] Add py.xkcd rule ('xkcd:sky blue', priority 51)
- [x] [M06-T08] Add py.cycle rule ('C0', priority 51)

### Rust Tasks (3 rules):
- [x] [M06-T09] Add rs.color32 rule (Color32::from_rgba, priority 52)
- [x] [M06-T10] Add rs.srgb rule (Srgb::new, priority 52)
- [x] [M06-T11] Add rs.rgba rule (Rgba([...]), priority 52)

### Tests:
- [x] [M06-TS01] Test file extension filtering works
- [x] [M06-TS02] Test language patterns only in correct files

---

## [x] Milestone M07: Terminal/ANSI Rules Migration (v0.3.6)
**Goal**: Add terminal color code detection (3 rules)

### Tasks:
- [x] [M07-T01] Add sgr.24bit rule (ESC[38;2;R;G;Bm, priority 60)
- [x] [M07-T02] Add sgr.8bit rule (ESC[38;5;Nm, priority 61)
- [x] [M07-T03] Add sgr.4bit rule (ESC[31m, priority 62)
- [x] [M07-T04] Implement SGR validation functions

### Tests:
- [x] [M07-TS01] Test escape sequence variations
- [x] [M07-TS02] Test RGB extraction from sequences
- [x] [M07-TS03] Test palette lookups

---

## [x] Milestone M08: Named Color Rules Migration (v0.3.7)
**Goal**: Add CSS named color detection (2 rules)

### Tasks:
- [x] [M08-T01] Add color.keyword.css rule (140+ colors, priority 200)
- [x] [M08-T02] Add color.keyword.system rule (Canvas/LinkText/etc, priority 201)
- [x] [M08-T03] Define CSS color name constants
- [x] [M08-T04] Define system color name constants

### Tests:
- [x] [M08-TS01] Test named colors require context
- [x] [M08-TS02] Test doesn't match plain words
- [x] [M08-TS03] Test system colors separate from named

---

## [x] Milestone M09: Heuristic Rules Migration (v0.3.8)
**Goal**: Add context-based heuristic rules (2 rules)

### Tasks:
- [x] [M09-T01] Add color.numeric.decimal rule (fillColor=16711680, priority 300)
- [x] [M09-T02] Add json.color rule (JSON context colors, priority 301)
- [x] [M09-T03] Implement heuristic validation

### Tests:
- [x] [M09-TS01] Test context requirements enforced
- [x] [M09-TS02] Test confidence scoring
- [x] [M09-TS03] Test JSON detection

---

## [x] Milestone M10: Output Format Integration (v0.3.9)
**Goal**: Integrate color output with glyphscan format

### Tasks:
- [x] [M10-T01] Update format_text_output to include RGB values
- [x] [M10-T02] Update format_json_output to include RGB/alpha values
- [x] [M10-T03] Maintain context brackets ⟨⟩ format from glyphscan
- [x] [M10-T04] Add match merging for adjacent matches
- [x] [M10-T05] Update categories list in help

### Tests:
- [x] [M10-TS01] Test output format with RGB values
- [x] [M10-TS02] Test JSON includes all metadata
- [x] [M10-TS03] Test match merging

---

## [x] Milestone M11: Testing & Documentation (v0.4.0)
**Goal**: Ensure all rules work correctly

### Tasks:
- [x] [M11-T01] Test all 32 color rules individually
- [x] [M11-T02] Test priority ordering and overlap prevention
- [x] [M11-T03] Test file extension filtering
- [x] [M11-T04] Test Unicode + color detection together
- [x] [M11-T05] Update README documentation
- [ ] [M11-T06] Remove colorscan.py after verification

### Tests:
- [x] [M11-TS01] Full regression test suite
- [x] [M11-TS02] Performance testing
- [x] [M11-TS03] Edge case testing

---

## Summary Statistics:
- **Total Color Rules**: 32
- **Total Validation Functions**: ~20
- **Categories Added**: 12 (hex, numeric, css-function, css-keyword, structure, terminal, javascript, python, rust, expression, heuristic, json)
- **Priority Range**: 50-1000 (50-300 for colors, 1000+ for Unicode)

## Complete Rule List by Priority:

### Priority 50-52: Language-Specific
1. js.canvas (50)
2. js.tinycolor (50)
3. js.chroma (50)
4. js.d3 (50)
5. py.matplotlib (51)
6. py.tab (51)
7. py.xkcd (51)
8. py.cycle (51)
9. rs.color32 (52)
10. rs.srgb (52)
11. rs.rgba (52)

### Priority 60-62: Terminal/ANSI
12. sgr.24bit (60)
13. sgr.8bit (61)
14. sgr.4bit (62)

### Priority 100-103: Hex Colors
15. color.hex.hash8 (100)
16. color.hex.hash6 (101)
17. color.hex.hash4 (102)
18. color.hex.hash3 (103)

### Priority 110-120: Numeric Hex
19. color.numeric.hex32 (110)
20. color.numeric.hex24 (111)
21. color.numeric.hex16 (112)
22. color.expr.bitpack (120)

### Priority 130-132: CSS Functions
23. color.func.rgb (130)
24. color.func.hsl (131)
25. color.func.modern (132)

### Priority 150-152: Structured Colors
26. color.struct.array (150)
27. color.struct.tuple (151)
28. color.struct.object (152)

### Priority 200-201: Named Colors
29. color.keyword.css (200)
30. color.keyword.system (201)

### Priority 300-301: Heuristics
31. color.numeric.decimal (300)
32. json.color (301)

### Priority 1000+: Unicode
33. unicode.literal.nonAscii (1000)

## Implementation Order:
1. M01 - Foundation (architecture changes)
2. M02-M09 - Rule migration (in milestone order)
3. M10 - Output integration
4. M11 - Testing and cleanup