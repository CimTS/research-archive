"""Derive isolated wave32 alternatives for the 64 qualified pairs in the F kernel."""
import json,re,hashlib,difflib
from collections import defaultdict,Counter
from pathlib import Path
import argparse, subprocess
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('bitcode',type=Path)
parser.add_argument('llvm_bin',type=Path)
parser.add_argument('output',type=Path)
args=parser.parse_args()
b=args.llvm_bin.resolve()
out=args.output.resolve()
out.mkdir(parents=True,exist_ok=False)
if hashlib.sha256(args.bitcode.read_bytes()).hexdigest() != '844542a42e5e926c1c00596475179e56e509bba39abcaafb176b69c39938b06b':
 raise SystemExit('The bitcode does not match the archived input.')
orig=subprocess.check_output([b/'llvm-dis',args.bitcode,'-o','-'],text=True)
import csv
evidence=Path(__file__).resolve().parents[1]/'evidence'
with (evidence/'c0-kernels.csv').open() as src:
 fn=next(r['symbol'] for r in csv.DictReader(src) if r['arm']=='B1' and r['kernel']=='F')
groups=json.loads((evidence/'address-groups.json').read_text())
f=re.search(r'^define amdgpu_kernel void @'+re.escape(fn)+r'\(.*?^}',orig,re.M|re.S);assert f
lines=f[0].splitlines();ops={};blocks={};loc={};block='entry';uses=defaultdict(list)
for i,line in enumerate(lines):
 if m:=re.match(r'^([\w.$-]+):',line):block=m[1]
 if m:=re.match(r'  (%[\w.$-]+) = (.*)',line):
  v,rhs=m.groups();ops[v]=rhs;blocks[v]=block;loc[v]=i
  for x in re.findall(r'%[\w.$-]+',rhs):uses[x].append(v)
def terms(v):return re.findall(r'%[\w.$-]+',ops[v])
def lane(v):
 if '@llvm.amdgcn.workitem.id.x()' in ops[v]:return v,0
 if m:=re.fullmatch(r'add nuw nsw i32 (%[\w.$-]+), (\d+)',ops[v]):
  if '@llvm.amdgcn.workitem.id.x()' in ops[m[1]]:return m[1],int(m[2])
 return None
def alignment(v):
 s=ops[v];res=0
 if m:=re.fullmatch(r'or disjoint i32 (%[\w.$-]+), 64',s):
  res=64;s=ops[m[1]]
 return res if re.fullmatch(r'shl i32 %[\w.$-]+, 7',s) else None
pairs=[]
for g in groups:
 if g['kind']!='aligned':continue
 block=g['block'];found=[]
 for v in [s for s in ops if blocks[s]==block and ops[s].startswith('sext i32 ')]:
  add=terms(v)[0]
  if not ops[add].startswith('add i32 '):continue
  a,x=terms(add)
  if lane(a):a,x=x,a
  if not lane(x) or lane(x)[1]!=32:continue
  lx=lane(x)[0];res=alignment(a);assert res==g['residue']
  bases=[z for z in uses[a] if ops[z].startswith('add i32 ') and lx in terms(z)]
  assert len(bases)==1,(a,bases)
  base=bases[0];ext=[z for z in uses[base] if ops[z].startswith('sext i32 ')]
  assert len(ext)==1 and loc[base]<loc[add]
  found.append(dict(b=block,x=lx,cap=x,common=a,res=res,add0=base,wide0=ext[0],add1=add,wide1=v))
 assert len(found)==1; pairs+=found
assert len(pairs)==64 and len(set(p['common'] for p in pairs))==64
protected={g['block'] for g in groups if g['kind']=='runtime stride'}
assert not ({blocks[p[key]] for p in pairs for key in ('add0','add1','wide1')} & protected)
(out/'matched-pairs.json').write_text(json.dumps(pairs,indent=2)+'\n')
for arm in ('roundtrip','bound','fields','flags','wide','call_range'):
 new=list(lines)
 lane_defs=set()
 def line(v,body):new[loc[v]]='  '+v+' = '+body
 for p in pairs:
  a,x,cap,one,two,w0,w1=[p[k] for k in ('common','x','cap','add0','add1','wide0','wide1')]
  xx='%cw.lane.'+x[1:]; yy=xx+'.32'
  if arm in ('bound','fields','call_range') and x not in lane_defs:
   op=ops[x].replace('range(i32 0, 1024)','range(i32 0, 32)') if arm=='call_range' else 'and i32 '+x+', 31'
   if arm=='call_range':assert op!=ops[x] and '@llvm.amdgcn.workitem.id.x()' in op
   new[loc[x]]+='\n  '+xx+' = '+op
   if arm in ('bound','call_range'):new[loc[x]]+='\n  '+yy+' = add i32 '+xx+', 32'
   lane_defs.add(x)
  if arm in ('bound','call_range'):
   line(one,'add i32 '+a+', '+xx);line(two,'add i32 '+a+', '+yy)
  elif arm=='fields':
   line(one,'or disjoint i32 '+a+', '+xx);line(two,'or disjoint i32 '+one+', 32')
  elif arm=='flags':
   for v in (one,two):line(v,ops[v].replace('add i32','add nsw i32',1))
  elif arm=='wide':
   line(w1,'add i64 '+w0+', 32')
 text=orig[:f.start()]+'\n'.join(new)+orig[f.end():]
 if arm=='roundtrip':assert text==orig
 ll=out/(arm+'.ll');bc=out/(arm+'.bc');ll.write_text(text)
 (out/(arm+'.diff')).write_text(''.join(difflib.unified_diff([s+'\n' for s in lines],('\n'.join(new)+'\n').splitlines(True),fromfile='original-F',tofile=arm,n=1)))
 subprocess.run([b/'llvm-as',ll,'-o',bc],check=True)
 ll.unlink()
 print(arm,bc.stat().st_size)
