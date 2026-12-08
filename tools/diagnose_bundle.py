"""Development-only DLL import/export comparison; no machine credentials."""
from pathlib import Path
import pefile
root=Path(__file__).resolve().parents[1]/'dist/EventTicketManagement/_internal'
files={p.name.lower():p for p in root.rglob('*.dll')}
files.update({p.name.lower():p for p in root.glob('*.dll')})
exports={}
for p in [root/'PySide6/QtCore.pyd',root/'PySide6/Qt6Core.dll',root/'PySide6/pyside6.abi3.dll',root/'shiboken6/shiboken6.abi3.dll']:
    pe=pefile.PE(str(p),fast_load=True); pe.parse_data_directories(directories=[1])
    for library in pe.DIRECTORY_ENTRY_IMPORT:
        key=library.dll.decode().lower()
        if key not in files: continue
        if key not in exports:
            dep=pefile.PE(str(files[key]),fast_load=True,max_symbol_exports=100000); dep.parse_data_directories(directories=[0]); exports[key]={s.name for s in dep.DIRECTORY_ENTRY_EXPORT.symbols}; dep.close()
        missing=[i.name.decode(errors='replace') for i in library.imports if i.name and i.name not in exports[key]]
        if missing: print(p.name,'->',files[key],missing)
    pe.close()
