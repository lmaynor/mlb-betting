import sys
from pathlib import Path

# Make the staging root importable so `model.<module>` resolves.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
