import os
import sys
from pathlib import Path

os.environ['APP_ENV'] = 'development'

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
