# GlyphScan - Unicode Character Scanner Product Requirements Document

## Overview
A Python command-line tool for scanning files to detect non-ASCII Unicode characters and other Unicode patterns, with configurable context display and multiple output formats.

## Project Structure
```
glyphscan/
├── glyphscan.py         # Main executable script with UV shebang
├── requirements.txt      # Dependencies (if not using UV inline)
├── test_files/          # Test files with various encodings
│   ├── ascii.txt
│   ├── utf8.txt
│   └── mixed.txt
└── README.md            # Documentation
```

## Core Features

### 1. Main Script (`glyphscan.py`)
- UV shebang script with inline dependencies
- Command-line interface using argparse
- Extensible rule system with Rule dataclass
- Automatic encoding detection (ASCII/UTF-8)
- Context extraction with configurable window

### 2. Command-Line Interface
```bash
# Basic usage
python glyphscan.py file.txt

# JSON output
python glyphscan.py --format json file.txt

# Custom context (characters)
python glyphscan.py --context-chars 50 file.txt

# Custom context (lines)
python glyphscan.py --context-lines 2 file.txt
```

### 3. Rule System
```python
@dataclass
class Rule:
    id: str
    category: str
    pattern: str
    description: str
    compiled_pattern: re.Pattern = field(init=False)

RULES = [
    Rule(
        id="unicode.literal.nonAscii",
        category="unicode.nonAscii",
        pattern=r'[^\x00-\x7F]',
        description="Any character outside ASCII (U+0080–U+10FFFF)"
    ),
    # Future rules can be added here
]
```

### 4. Output Formats

#### Text Format (default):
```
src/app.tsx:128:17  [unicode.nonAscii]  …contextBefore…⟨MATCH⟩…contextAfter…
```

#### JSON Format:
```json
[
  {
    "file": "src/app.tsx",
    "line": 128,
    "col": 17,
    "offset": 3456,
    "id": "unicode.literal.nonAscii",
    "category": "unicode.nonAscii",
    "match": "é",
    "contextBefore": "const name = ",
    "contextAfter": "tienne; // French"
  }
]
```

## Key Implementation Details
- Use `chardet` library for encoding detection
- Handle file reading with detected encoding
- Process file line by line for memory efficiency
- For each match, calculate byte offset and column position
- Extract context respecting newlines within character window
- Support both character-based and line-based context modes
- Report multiple matches individually if outside context window

## Context Display Rules
- Default: 30 characters before and after match
- Character mode: Include newlines if they fit within character count
- Line mode: Show specified number of lines before/after
- Handle matches at file boundaries gracefully

## Dependencies
- `chardet` - for encoding detection
- Python 3.8+ standard library (re, json, argparse, dataclasses)

## Testing Approach
1. Create test files with various Unicode characters
2. Test ASCII-only files
3. Test UTF-8 files with various Unicode ranges
4. Test mixed content files
5. Verify JSON and text output formats
6. Test context extraction at file boundaries
7. Test multiple matches per line

## Deliverables
1. Single Python script with UV shebang support
2. Extensible rule system for future Unicode pattern additions
3. Both text and JSON output formats
4. Configurable context windows (chars or lines)
5. Automatic encoding detection

## Future Extensions
- Additional Unicode pattern rules (homoglyphs, invisible characters, etc.)
- Rule severity levels
- Allowlist/ignore patterns
- Directory scanning with glob patterns
- Parallel processing for multiple files
- HTML output format with highlighting