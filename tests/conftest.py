import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
# keep tests away from the real user folders
_tmp = tempfile.mkdtemp(prefix="sfs-tests-")
os.environ.setdefault("STORY_FILM_CACHE", os.path.join(_tmp, "cache"))
