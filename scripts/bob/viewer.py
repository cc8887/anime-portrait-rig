"""Create a standalone viewer. Requires only a recent Python 3."""

from pathlib import Path
import gzip, sys, base64

p = Path(sys.argv[1])
code = Path(__file__).with_name("viewer.template.html").read_text(encoding="utf-8")
payload = base64.b64encode(gzip.compress(p.read_bytes(), compresslevel=5, mtime=0)).decode("ascii")
p.with_name("Viewer.html").write_text(code.replace("__PAYLOAD__", payload), encoding="utf-8")
