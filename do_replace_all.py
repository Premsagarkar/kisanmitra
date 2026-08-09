import os
import re

def replace_in_file(filepath):
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
    except Exception:
        return

    original_content = content
    
    # 1. AI Crop Disease Detection -> Crop Disease Detection
    content = re.sub(r'AI Crop Disease Detection', 'Crop Disease Detection', content, flags=re.IGNORECASE)
    
    # 2. Smart Farming Assistant -> Kisan Mitra
    content = re.sub(r'Smart Farming Assistant', 'Kisan Mitra', content, flags=re.IGNORECASE)
    
    # 3. Smart Farming -> Kisan Mitra
    content = re.sub(r'Smart Farming', 'Kisan Mitra', content, flags=re.IGNORECASE)
    
    # 4. AgroSathi -> Kisan Mitra (App Name)
    content = re.sub(r'\bAgroSathi\b', 'Kisan Mitra', content)
    
    # 5. Remove "AI" everywhere it appears (visible word)
    # E.g., "AI-Powered" -> "Powered"
    content = re.sub(r'\bAI\b[-\s]*', '', content)
    
    # 6. RadiX ai -> Kisan Mitra (App Name)
    content = re.sub(r'RadiX ai', 'Kisan Mitra', content, flags=re.IGNORECASE)

    if content != original_content:
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)
        print(f"Updated {filepath}")

root_dir = r'c:\Users\Prem.C.Sagarkar\Desktop\BASH\PBL\AgroSathiDjango'
for root, dirs, files in os.walk(root_dir):
    if 'venv' in root or '.git' in root or 'scratch' in root or 'migrations' in root or '.vscode' in root:
        continue
    for file in files:
        if file.endswith(('.html', '.js', '.css', '.ts', '.py', '.txt', '.md', '.bat', '.sh')):
            replace_in_file(os.path.join(root, file))

print("Done do_replace_all")
