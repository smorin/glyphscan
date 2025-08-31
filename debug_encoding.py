#!/usr/bin/env python3
import chardet
from pathlib import Path

file_path = Path("test_files/utf8.txt")
with open(file_path, 'rb') as f:
    raw_data = f.read()
    result = chardet.detect(raw_data)
    print(f"Detected encoding: {result}")
    
# Try reading with UTF-8
with open(file_path, 'r', encoding='utf-8') as f:
    content = f.read()
    print(f"\nFirst 200 chars with UTF-8:")
    print(content[:200])