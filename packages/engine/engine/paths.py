import gzip, json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "data"
LANG = ROOT / "languages/fr"
DIST = ROOT / "packages/font/dist"
MODEL = LANG / "model.json.gz"

def load_model(path=MODEL): return json.loads(gzip.decompress(Path(path).read_bytes()))
def save_model(model, path):
    Path(path).write_bytes(gzip.compress(json.dumps(model, ensure_ascii=False, separators=(",", ":")).encode(), 9, mtime=0))
