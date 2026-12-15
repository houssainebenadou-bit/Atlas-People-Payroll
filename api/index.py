import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("ATLAS_DB", "/tmp/atlas.db")
from app import app
