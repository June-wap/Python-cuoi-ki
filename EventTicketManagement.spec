# Reproducible one-folder build, deliberately excludes .env, tests and test harnesses.
from pathlib import Path
root=Path(SPECPATH)
a=Analysis([str(root/'launch.py')],pathex=[str(root)],binaries=[],
    datas=[(str(root/'assets/fonts'),'assets/fonts'),(str(root/'database'),'database')],
    hiddenimports=['sqlalchemy.dialects.mssql.pyodbc','tzdata'],
    hookspath=[],hooksconfig={'matplotlib':{'backends':['QtAgg']}},runtime_hooks=[],
    excludes=['pytest','tkinter','PyQt5','PyQt6','PySide2','IPython','notebook'],noarchive=False)
# Qt 6.12's wheel ships a newer compatible VC runtime than Python 3.11.
# Keep one modern root runtime so the bootloader cannot preload Python's older DLL.
import PySide6
qt=Path(PySide6.__file__).parent
for name in ['vcruntime140.dll','vcruntime140_1.dll','msvcp140.dll','msvcp140_1.dll','msvcp140_2.dll']:
    bundled=qt/name
    if bundled.is_file():
        matches=[i for i,(dest,source,kind) in enumerate(a.binaries) if '/' not in dest and '\\' not in dest and dest.lower()==name]
        if matches:
            for i in matches: a.binaries[i]=(a.binaries[i][0],str(bundled),'BINARY')
        else: a.binaries.append((name,str(bundled),'BINARY'))
# Qt uses Windows' system ICU API (unversioned symbols). Build-tool Poppler on
# PATH ships a different ICU ABI under the same filename: never redistribute it.
a.binaries=[entry for entry in a.binaries if 'windowsapps' not in entry[1].lower() and not (entry[0].lower() in {'icuuc.dll','icudt78.dll'} and 'poppler' in entry[1].lower())]
pyz=PYZ(a.pure)
exe=EXE(pyz,a.scripts,[],exclude_binaries=True,name='EventTicketManagement',debug=False,
    bootloader_ignore_signals=False,strip=False,upx=False,console=True)
coll=COLLECT(exe,a.binaries,a.datas,strip=False,upx=False,name='EventTicketManagement')
