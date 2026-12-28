from pathlib import Path
import json,re,html,sys,collections
import xml.etree.ElementTree as ET
import UnityPy
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent))
import display_data as dd,font_fallback as fo
base=here.parent/'releases/candidate-20261227-204031-034887-a62bbedeb7eb'
source=base/'data/resources.assets'
env=UnityPy.load(str(source))
obj=env.file.objects[170].read()
data=json.loads(obj.m_Script)
cat=dd.Catalog()
audit=[]
rx=re.compile(r'(<tmpro\b[^>]*?\btext=")([^"]*)(")',re.I)
def convert(m):
 v=m[2]
 raw=html.unescape(v)
 if not re.search('[a-zA-Z]',dd.MARK.sub('',raw)):return m[0]
 z=cat.card(v).replace('他花了数百年积累力量。','他花了数百年增强力量。')
 assert z and dd.HAN.search(z) and dd.text_controls(raw)==dd.text_controls(z),(v,z)
 audit.append((key,raw,z))
 return m[1]+html.escape(z,quote=True).replace('&#x27;','&apos;')+m[3]
for key,entry in data.items():
 u=entry.get('uxmlText')
 if not u: continue
 z=rx.sub(convert,u)
 if z!=u:
  assert rx.sub(r'\1\3',u)==rx.sub(r'\1\3',z)
  ET.fromstring('<root>'+z+'</root>')
  entry['uxmlText']=z
print(len(data),len(set(k for k,v,z in audit)),len(audit),len(set(v for k,v,z in audit)))
print([r for r in audit if 'token pile' in r[1]])
dd.save(here/'audit.json',audit)
need=set(re.findall('[\u3400-\u9fff\u3000-\u303f\uff00-\uffef]',''.join(z for k,v,z in audit)))
stats=dd.load(base/'audit.json')['modified']['resources.assets']['font']
print(fo.check(env,need,stats))
obj.m_Script=json.dumps(data,ensure_ascii=False,separators=(',',':'))
obj.save()
out=env.file.save()
f=UnityPy.load(out).file
old=UnityPy.load(str(source)).file
assert set(f.objects)==set(old.objects)
assert [p for p in old.objects if f.objects[p].get_raw_data()!=old.objects[p].get_raw_data()]==[170]
assert json.loads(f.objects[170].read().m_Script)==data
(here/'resources.assets').write_bytes(out)
print(dd.H(out))


