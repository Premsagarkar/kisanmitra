import os
import re

directories = [
    r'c:\Users\Prem.C.Sagarkar\Desktop\BASH\PBL\AgroSathiDjango\agro\templates',
    r'c:\Users\Prem.C.Sagarkar\Desktop\BASH\PBL\AgroSathiDjango\agro\static',
    r'c:\Users\Prem.C.Sagarkar\Desktop\BASH\PBL\AgroSathiDjango\staticfiles',
    r'c:\Users\Prem.C.Sagarkar\Desktop\BASH\PBL\AgroSathiDjango\agro\views.py',
    r'c:\Users\Prem.C.Sagarkar\Desktop\BASH\PBL\AgroSathiDjango\agro\forms.py',
    r'c:\Users\Prem.C.Sagarkar\Desktop\BASH\PBL\AgroSathiDjango\agro\urls.py'
]

def replace_in_file(filepath):
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()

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
    # E.g., "AI-Powered" -> "-Powered" -> "Powered" (let's do AI-? ? -> )
    content = re.sub(r'\bAI\b[-\s]*', '', content)
    
    # 6. RadiX ai -> Kisan Mitra (App Name)
    content = re.sub(r'RadiX ai', 'Kisan Mitra', content, flags=re.IGNORECASE)

    if content != original_content:
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)
        print(f"Updated {filepath}")

for d in directories:
    if os.path.isfile(d):
        replace_in_file(d)
    elif os.path.isdir(d):
        for root, dirs, files in os.walk(d):
            for file in files:
                if file.endswith(('.html', '.js', '.css', '.ts', '.py')):
                    replace_in_file(os.path.join(root, file))

print("Done")
