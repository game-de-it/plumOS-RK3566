"""Bundle the desktop translations and localize the macOS permission prompts."""
from pathlib import Path
import plistlib
import json
import shutil
import sys

out=Path(sys.argv[1])
(out/'setup-lang').mkdir(exist_ok=True,parents=True)
for source in (Path(__file__).resolve().parent.parent/'setup-lang').glob('*.json'):
    shutil.copyfile(source, out/'setup-lang'/source.name)
    locale='zh-Hans' if source.stem=='ch' else source.stem
    folder=out/(locale+'.lproj')
    folder.mkdir(exist_ok=True)
    text=json.loads(source.read_text())
    (folder/'InfoPlist.strings').write_bytes(plistlib.dumps({
        'NSBluetoothAlwaysUsageDescription':text['useBluetooth'],
        'NSLocalNetworkUsageDescription':text['useNetwork']}))
