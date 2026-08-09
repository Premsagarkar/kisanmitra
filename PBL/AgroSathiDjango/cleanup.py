import os
import shutil
from pathlib import Path
import stat

def remove_readonly(func, path, excinfo):
    try:
        os.chmod(path, stat.S_IWRITE)
        func(path)
    except Exception as e:
        print(f"Failed to remove {path}: {e}")

project_dir = Path(r"c:\Users\Prem.C.Sagarkar\Desktop\BASH\PBL\AgroSathiDjango")

# Backup db.sqlite3
db_file = project_dir / "db.sqlite3"
if db_file.exists():
    shutil.copy2(db_file, project_dir / "db.sqlite3.backup")
    print("Backed up db.sqlite3 to db.sqlite3.backup")

print("Deleting __pycache__ and *.pyc...")
for p in project_dir.rglob("__pycache__"):
    if p.is_dir():
        shutil.rmtree(p, onerror=remove_readonly)
        print(f"Deleted {p}")

for p in project_dir.rglob("*.pyc"):
    if p.is_file():
        p.unlink()
        print(f"Deleted {p}")

to_delete = [
    project_dir / "venv",
    project_dir / "staticfiles",
    project_dir / "db.sqlite3",
    project_dir / "ProjectFiles.txt",
    project_dir / "scratch",
    project_dir / "start_agrosathi.bat",
    project_dir / "powershell.bat",
    project_dir / "setup.bat",
    project_dir / "run.bat",
    project_dir / "start.sh",
]

for item in to_delete:
    if item.exists():
        if item.is_dir():
            shutil.rmtree(item, onerror=remove_readonly)
        else:
            item.unlink()
        print(f"Deleted {item}")

# Delete old test images in agro/uploads
uploads_dir = project_dir / "agro" / "uploads"
if uploads_dir.exists():
    for p in uploads_dir.rglob("*"):
        if p.is_file():
            name = p.name.lower()
            if "leaf.jpg" in name or "screenshot_" in name or "11-4-maps" in name or "green" in name or "original" in name or "_" in name:
                p.unlink()
                print(f"Deleted upload {p}")

# Delete extra scripts in scripts/ except test_gemini.py
scripts_dir = project_dir / "scripts"
if scripts_dir.exists():
    for p in scripts_dir.glob("test_*.py"):
        if p.name != "test_gemini.py":
            p.unlink()
            print(f"Deleted script {p}")

print("Cleanup complete.")
