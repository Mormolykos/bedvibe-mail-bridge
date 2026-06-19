"""Launch the BedVibe Mail Bridge desktop app."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

try:
    from gui.main import main
except ImportError as e:
    print("The desktop app needs PySide6 (and other deps).")
    print("  python -m venv .venv && .venv\\Scripts\\activate && pip install -r requirements.txt")
    print("Detail:", e)
    sys.exit(1)

if __name__ == "__main__":
    main()
