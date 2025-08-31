# GlyphScan - Unicode Character Scanner

A Python command-line tool for detecting non-ASCII Unicode characters in files with configurable context display.

## Features

- Detects all non-ASCII characters (U+0080–U+10FFFF)
- Automatic encoding detection (ASCII/UTF-8)
- Configurable context windows (character or line-based)
- Multiple output formats (text and JSON)
- Grouping of consecutive non-ASCII characters (optional)
- Extensible rule system for future Unicode patterns

## Installation

This script uses UV (Python package manager) with inline dependencies. Just make it executable:

```bash
chmod +x glyphscan.py
```

## Usage

### Basic Scan
```bash
./glyphscan.py file.txt
```

### JSON Output
```bash
./glyphscan.py --format json file.txt
```

### Custom Context (Characters)
```bash
./glyphscan.py --context-chars 50 file.txt
```

### Custom Context (Lines)
```bash
./glyphscan.py --context-lines 2 file.txt
```

### Group Consecutive Non-ASCII Characters
```bash
./glyphscan.py --group file.txt
```

## Output Formats

### Text Format (Default)

Individual matches:
```
src/app.tsx:128:17  [unicode.nonAscii]  …contextBefore…⟨MATCH⟩…contextAfter…
```

Grouped matches (with --group):
```
src/app.tsx:128:17-20  [unicode.nonAscii]  …contextBefore…⟨GROUPED_MATCHES⟩…contextAfter…
```

### JSON Format

Individual matches:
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

Grouped matches (with --group):
```json
[
  {
    "file": "src/app.tsx",
    "line": 128,
    "col": 17,
    "offset": 3456,
    "id": "unicode.literal.nonAscii",
    "category": "unicode.nonAscii",
    "match": "Étienne",
    "contextBefore": "const name = ",
    "contextAfter": "; // French",
    "endLine": 128,
    "endCol": 24,
    "endOffset": 3463
  }
]
```

## Command-Line Options

- `file`: File to scan (required)
- `--format`: Output format: `text` or `json` (default: text)
- `--context-chars`: Number of characters to show before/after match (default: 30)
- `--context-lines`: Number of lines to show before/after match (overrides --context-chars)
- `--group`: Group consecutive non-ASCII characters into single entries

## Exit Codes

- `0`: No non-ASCII characters found
- `1`: Non-ASCII characters detected

## Examples

### Scan a Python file
```bash
./glyphscan.py main.py
```

### Scan with JSON output for processing
```bash
./glyphscan.py --format json data.csv | jq '.[] | select(.match == "€")'
```

### Scan with more context
```bash
./glyphscan.py --context-lines 3 config.yaml
```

### Group consecutive non-ASCII characters
```bash
# Reduces output by grouping consecutive characters
./glyphscan.py --group data.txt

# Combine with JSON for programmatic processing
./glyphscan.py --group --format json data.txt
```

## Extending with New Rules

The scanner uses an extensible rule system. To add new Unicode detection patterns, edit the `RULES` list in `glyphscan.py`:

```python
RULES = [
    Rule(
        id="unicode.literal.nonAscii",
        category="unicode.nonAscii",
        pattern=r'[^\x00-\x7F]',
        description="Any character outside ASCII"
    ),
    # Add new rules here
]
```

## Dependencies

- Python 3.8+
- chardet (automatically installed via UV)

## License

MIT