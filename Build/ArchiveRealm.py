"""Archive the staged Win64 Shipping game and verify every file before publishing."""
from pathlib import Path
import hashlib
import zipfile
import argparse

project=Path(__file__).resolve().parents[1]
stage=project/"Saved"/"StagedBuilds"/"Windows"
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("extract",nargs="?",type=Path)
parser.add_argument("--output",type=Path,default=project/"发行"/"双界调律-Windows-x64.zip")
args=parser.parse_args()
out=args.output.resolve()
required=("RealmShift.exe","RealmShift/Binaries/Win64/RealmShift-Win64-Shipping.exe",
          "RealmShift/Content/Paks/RealmShift-Windows.ucas","RealmShift/Content/Paks/RealmShift-Windows.utoc",
          "RealmShift/Content/Paks/RealmShift-Windows.pak","Engine/Extras/Redist/en-us/vc_redist.x64.exe")
for name in required:
    if not (stage/name).is_file():
        raise FileNotFoundError(stage/name)
out.parent.mkdir(exist_ok=True)
pending=out.with_suffix(".zip.partial")
with zipfile.ZipFile(pending,"w",zipfile.ZIP_DEFLATED,compresslevel=5,allowZip64=True) as package:
    for file in sorted(stage.rglob("*")):
        if file.is_file() and file.suffix.lower()!=".pdb" and not file.name.startswith("Manifest_"):
            package.write(file,file.relative_to(stage).as_posix())
    package.write(project/"Build"/"Windows"/"游玩说明.txt","游玩说明.txt")
    package.write(project/"Content"/"Fonts"/"OFL.txt","Licenses/NotoSansSC.txt")
with zipfile.ZipFile(pending) as package:
    problem=package.testzip()
    if problem:
        raise ValueError("CRC failed for "+problem)
    for name in required:
        package.getinfo(name)
    if args.extract:
        extract=args.extract.resolve()
        if extract.exists() and any(extract.iterdir()):
            raise ValueError("Verification needs an empty extraction directory")
        package.extractall(extract)
pending.replace(out)
with out.open("rb") as stream:
    print("SHA256",hashlib.file_digest(stream,"sha256").hexdigest())
print("ZIP BYTES",out.stat().st_size)
