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
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Tuple
from pathlib import Path
import chardet


@dataclass
class Rule:
    """Represents a Unicode detection rule."""
    id: str
    category: str
    pattern: str
    description: str
    compiled_pattern: re.Pattern = field(init=False)
    
    def __post_init__(self):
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


# Registry of rules - easily extensible
RULES = [
    Rule(
        id="unicode.literal.nonAscii",
        category="unicode.nonAscii",
        pattern=r'[^\x00-\x7F]',
        description="Any character outside ASCII (U+0080–U+10FFFF)"
    ),
]


class UnicodeScanner:
    """Scanner for detecting Unicode patterns in files."""
    
    def __init__(self, context_chars: int = 30, context_lines: Optional[int] = None, group: bool = False):
        self.context_chars = context_chars
        self.context_lines = context_lines
        self.group = group
        self.rules = RULES
    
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
        """Scan a file for Unicode patterns."""
        matches = []
        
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
        
        # Apply each rule
        for rule in self.rules:
            if self.group:
                # Use pattern that matches consecutive non-ASCII characters
                grouped_pattern = re.compile(r'[^\x00-\x7F]+')
                for match in grouped_pattern.finditer(content):
                    match_start = match.start()
                    match_end = match.end()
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
            else:
                # Original behavior - individual character matches
                for match in rule.compiled_pattern.finditer(content):
                    match_start = match.start()
                    match_end = match.end()
                    match_text = match.group()
                    
                    # Calculate line and column
                    lines_before = content[:match_start].split('\n')
                    line_num = len(lines_before)
                    col_num = len(lines_before[-1]) + 1  # 1-indexed
                    
                    # Extract context
                    context_before, context_after = self.extract_context(
                        content, match_start, match_end
                    )
                    
                    matches.append(Match(
                        file=str(file_path),
                        line=line_num,
                        col=col_num,
                        offset=match_start,
                        id=rule.id,
                        category=rule.category,
                        match=match_text,
                        context_before=context_before,
                        context_after=context_after
                    ))
        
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
            
            line = f"{location}  [{match.category}]  {context_before}⟨{match_display}⟩{context_after}"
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
            
            output.append(entry)
        
        return json.dumps(output, indent=2, ensure_ascii=False)


def main():
    parser = argparse.ArgumentParser(
        description='Scan files for Unicode characters and patterns'
    )
    parser.add_argument('file', type=str, help='File to scan')
    parser.add_argument(
        '--format', 
        choices=['text', 'json'], 
        default='text',
        help='Output format (default: text)'
    )
    parser.add_argument(
        '--context-chars',
        type=int,
        default=30,
        help='Number of characters to show before/after match (default: 30)'
    )
    parser.add_argument(
        '--context-lines',
        type=int,
        help='Number of lines to show before/after match (overrides --context-chars)'
    )
    parser.add_argument(
        '--group',
        action='store_true',
        help='Group consecutive non-ASCII characters into single entries'
    )
    
    args = parser.parse_args()
    
    # Create scanner
    scanner = UnicodeScanner(
        context_chars=args.context_chars,
        context_lines=args.context_lines,
        group=args.group
    )
    
    # Scan file
    file_path = Path(args.file)
    if not file_path.exists():
        print(f"Error: File '{args.file}' not found", file=sys.stderr)
        sys.exit(1)
    
    matches = scanner.scan_file(file_path)
    
    # Output results
    if args.format == 'json':
        print(scanner.format_json_output(matches))
    else:
        output = scanner.format_text_output(matches)
        if output:
            print(output)
    
    # Exit with status based on whether matches were found
    sys.exit(0 if not matches else 1)


if __name__ == '__main__':
    main()