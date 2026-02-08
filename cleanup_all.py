# cleanup_all.py
import shutil
import os
from pathlib import Path

def cleanup():
    print("Cleaning up data directories...")
    
    directories = [
        "data/processed",
        "data/aggregated", 
        "data/audit_logs",
        "outputs/plots",
        "outputs/report"
    ]
    
    for dir_path in directories:
        path = Path(dir_path)
        if path.exists():
            print(f"Cleaning {dir_path}...")
            # Remove all files and subdirectories
            for item in path.glob("*"):
                if item.is_file():
                    try:
                        item.unlink()
                        print(f"  Removed file: {item.name}")
                    except Exception as e:
                        print(f"  Could not remove {item}: {e}")
                elif item.is_dir():
                    try:
                        shutil.rmtree(item)
                        print(f"  Removed directory: {item.name}")
                    except Exception as e:
                        print(f"  Could not remove {item}: {e}")
    
    print("\nCleanup complete! Run pipeline.py to start fresh.")

if __name__ == "__main__":
    cleanup()