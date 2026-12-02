"""Refresh the established release route filenames from the authored four-chapter journey."""
from pathlib import Path
routes=Path(__file__).parent
for chapter in ("Street","Climb","Call"):
    source=routes/("Foundry"+chapter+".route")
    (routes/("Release"+chapter+".route")).write_text(source.read_text(encoding="utf-8"),encoding="utf-8")

    if chapter != "Call":
        # A frame sample excludes review camera moves and synchronous screenshot readbacks.
        lines = source.read_text(encoding="utf-8").splitlines()
        camera_commands = ("shot ", "portrait ", "detail ", "handdetail ", "viewat ")
        lines = [line for line in lines if line != "backview" and not line.startswith(camera_commands)]
        if "key Escape" in lines:
            lines = lines[:len(lines)-1-lines[::-1].index("key Escape")]
        (routes/("FoundryFrame"+chapter+".route")).write_text("\n".join(lines)+"\n", encoding="utf-8")
