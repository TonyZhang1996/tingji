"""Tingji's Cocoa front end and offline speaker worker in one app bundle."""
import os
from pathlib import Path
import runpy

from PyInstaller.utils.hooks import collect_data_files, copy_metadata


root = Path(SPECPATH).resolve().parents[1]
work = Path(os.environ["TINGJI_MACOS_WORK"])
vendor = work / "vendor"
speaker = vendor / "3d-speaker"
version = runpy.run_path(str(root / "meeting_tool/version.py"))["__version__"]
icon = str(work / "Tingji.icns")

datas = [
    (str(root / "web/dist"), "web/dist"),
    (str(speaker / "pretrained_models"), "models/3d-speaker/pretrained_models"),
    (str(speaker / "LICENSE"), "licenses/3d-speaker"),
    (str(root / "web/SHADCN-LICENSE.txt"), "licenses/web"),
]
datas += collect_data_files("silero_vad") + collect_data_files("webview")
for name in ("torch", "torchaudio", "silero-vad", "onnxruntime", "numpy", "scipy", "scikit-learn", "pywebview"):
    datas += copy_metadata(name)

analysis = Analysis(
    [str(root / "desktop.py")],
    pathex=[str(root), str(speaker)],
    binaries=[(str(vendor / "bin" / name), "bin") for name in ("ffmpeg", "ffprobe")],
    datas=datas,
    hiddenimports=["webview.platforms.cocoa", "speakerlab.models.campplus.DTDNN",
                   "sklearn.utils._cython_blas"],
    excludes=["tkinter", "torchvision", "tensorflow", "transformers", "triton",
              "matplotlib", "IPython", "notebook", "pytest"],
)
pyz = PYZ(analysis.pure)
exe = EXE(pyz, analysis.scripts, [], exclude_binaries=True, name="Tingji", console=False,
          argv_emulation=False, strip=False, upx=False, target_arch="arm64")
files = COLLECT(exe, analysis.binaries, analysis.datas, strip=False, upx=False, name="Tingji")
app = BUNDLE(files, name="Tingji.app", icon=icon, version=version,
             bundle_identifier="com.tonyzhang1996.tingji", info_plist={
                 "CFBundleName": "听记",
                 "CFBundleDisplayName": "听记",
                 "LSMinimumSystemVersion": "13.0",
                 "NSHighResolutionCapable": True,
                 "NSAppTransportSecurity": {"NSAllowsLocalNetworking": True},
             })
