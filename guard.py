from pathlib import Path
import json,hashlib
here=Path(__file__).resolve().parent
def compile_labels(source,original):
 glyph=(here/'guard.bc3').read_bytes()
 assert len(glyph)==11*38*16
 for number,offset in [(1,7844784),(3,15636192)]:
  name=f'sharedassets{number}.assets.resS'
  raw=bytearray((source/name).read_bytes())
  assert hashlib.sha256(raw).hexdigest()==original['hr_Data/'+name]
  for i in range(11):
   start=offset+((52+i)*64+13)*16
   raw[start:start+608]=glyph[i*608:(i+1)*608]
  (here/name).write_bytes(raw)
if __name__=='__main__':
 compile_labels(Path(r'D:\steam\steamapps\common\Hero Realms\hr_Data'),json.loads((here.parent/'trial-origin.json').read_text())['files'])
