# clean_unicode.py
import os
import re

def clean_file(filepath):
    """Remove all Unicode symbols from a file"""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # List of Unicode symbols to replace
        unicode_symbols = [
            '[OK]', '[FAIL]', '->', '[TAXI]', '[MAP]', '[CAR]', '[MONEY]', '[RAIN]', '[SEARCH]', '[CHART]',
            '[CLIPBOARD]', '[BOOKS]', '[GEAR]', '[PARTY]', '[X]', '[CHECK]', '[WARN]', '[INFO]', '[!]', '[?]',
            '[*]', '[**]', '[***]', '[FIRE]', '[WATER]', '[IDEA]', '[UP]', '[DOWN]', '[REFRESH]', '[TIMER]',
            '[WORLD]', '[CITY]', '[RAIN2]', '[CLOUD]', '[RAINBOW]', '[TARGET]', '[TOOL]', '[FOLDER]', '[FILE]', '[LINK]'
        ]
        
        # Replace with ASCII equivalents
        replacements = {
            '[OK]': '[OK]',
            '[FAIL]': '[FAIL]',
            '->': '->',
            '[TAXI]': '[TAXI]',
            '[MAP]': '[MAP]',
            '[CAR]': '[CAR]',
            '[MONEY]': '[MONEY]',
            '[RAIN]': '[RAIN]',
            '[SEARCH]': '[SEARCH]',
            '[CHART]': '[CHART]',
            '[CLIPBOARD]': '[CLIPBOARD]',
            '[BOOKS]': '[BOOKS]',
            '[GEAR]': '[GEAR]',
            '[PARTY]': '[PARTY]',
            '[X]': '[X]',
            '[CHECK]': '[CHECK]',
            '[WARN]': '[WARN]',
            '[INFO]': '[INFO]',
            '[!]': '[!]',
            '[?]': '[?]',
            '[*]': '[*]',
            '[**]': '[**]',
            '[***]': '[***]',
            '[FIRE]': '[FIRE]',
            '[WATER]': '[WATER]',
            '[IDEA]': '[IDEA]',
            '[UP]': '[UP]',
            '[DOWN]': '[DOWN]',
            '[REFRESH]': '[REFRESH]',
            '[TIMER]': '[TIMER]',
            '[WORLD]': '[WORLD]',
            '[CITY]': '[CITY]',
            '[RAIN2]': '[RAIN2]',
            '[CLOUD]': '[CLOUD]',
            '[RAINBOW]': '[RAINBOW]',
            '[TARGET]': '[TARGET]',
            '[TOOL]': '[TOOL]',
            '[FOLDER]': '[FOLDER]',
            '[FILE]': '[FILE]',
            '[LINK]': '[LINK]'
        }
        
        changed = False
        for symbol in unicode_symbols:
            if symbol in content:
                content = content.replace(symbol, replacements.get(symbol, ''))
                changed = True
        
        # Also replace any remaining Unicode characters with regex
        # This catches any we missed
        content = re.sub(r'[^\x00-\x7F]+', '', content)
        
        if changed:
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(content)
            print(f"Cleaned: {filepath}")
            return True
        return False
        
    except Exception as e:
        print(f"Error cleaning {filepath}: {e}")
        return False

# Clean all Python files
files_cleaned = 0
for root, dirs, files in os.walk('.'):
    for file in files:
        if file.endswith('.py'):
            filepath = os.path.join(root, file)
            if clean_file(filepath):
                files_cleaned += 1

print(f"\nCleaned {files_cleaned} files of Unicode symbols!")
print("\nNow run: python pipeline.py")