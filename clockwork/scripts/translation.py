"""Lift the actual post-Nary output-index instructions, with the common destination and row as cutpoints."""
from ircheck import *
import argparse
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('runs',type=Path,help='Parent directory of base, mask, wide and split')
parser.add_argument('output',type=Path,help='New output directory')
args=parser.parse_args()
args.output.mkdir(parents=True,exist_ok=False)
import z3 as z
from functools import lru_cache
X,R,S=[z.BitVec(x,32) for x in ['x','row','block_x']]
tested={}; rows=[]
def run(arm):
 body=read(args.runs/arm/'pass.raw.zst')[-1]
 b,n,e,d,s,o=parse(body)
 @lru_cache(None)
 def value(v,w):
  yes=z.BoolVal(True)
  if not v.startswith('%'):return z.BitVecVal(int(v),w),yes
  l=d[v]
  if '@llvm.amdgcn.workitem.id.x()' in l:return X,yes
  if re.fullmatch(r'shl(?: (?:nuw|nsw))* i32 '+W+', 7',l):return R,yes
  if m:=re.fullmatch(r'icmp eq i16 ('+W+'), 32',l):
   ptr=re.search(r'load i16, ptr addrspace\(4\) ('+W+')',d[m[1]])[1]
   base=re.fullmatch(r'getelementptr inbounds nuw i8, ptr addrspace\(4\) ('+W+'), i64 12',d[ptr])[1]
   assert '@llvm.amdgcn.implicitarg.ptr()' in d[base] and '!noundef' in d[m[1]]
   return S==32,yes
  if m:=re.fullmatch(r'select i1 ('+W+r'), i(32|64) ('+W+r'), i\2 ('+W+')',l):
   c,dc=value(m[1],1);a,da=value(m[3],int(m[2]));b,db=value(m[4],int(m[2]));return z.If(c,a,b),z.And(dc,z.If(c,da,db))
  if m:=re.fullmatch(r'(zext|sext)( nneg)? i32 ('+W+') to i64',l):
   a,ok=value(m[3],32);return (z.ZeroExt if m[1]=='zext' else z.SignExt)(32,a),z.And(ok,a>=0 if m[2] else yes)
  if m:=re.fullmatch(r'(add|and|or)((?: (?:nsw|nuw|disjoint))*) i(32|64) ([-%\w.$]+), ([-%\w.$]+)',l):
   op,flags,width,a,b=m.groups();width=int(width);a,da=value(a,width);b,db=value(b,width)
   q={'add':lambda:a+b,'and':lambda:a&b,'or':lambda:a|b}[op]()
   ok=[da,db]
   if 'nsw' in flags:ok.append(z.SignExt(1,a)+z.SignExt(1,b)==z.SignExt(1,q))
   if 'nuw' in flags:ok.append(z.UGE(q,a))
   if 'disjoint' in flags:ok.append(a&b==0)
   return q,z.And(*ok)
  raise ValueError((v,l))
 terms=[]
 for i,j,v,al,l in s:
  if al!='8':continue
  aq=[];root=v
  while m:=re.fullmatch(r'getelementptr(?: inbounds)?(?: nuw)? (\[8 x i8\]|i8), ptr addrspace\(1\) ('+W+r'), i64 ([-%\w.$]+)',d.get(root,'')):
   aq.append((8 if m[1]!='i8' else 1,m[3]));root=m[2]
  if root!='%9':continue
  assert aq[-1][0]==8 and d[aq[-1][1]].startswith('zext ')
  t=z.BitVecVal(0,64);oks=[]
  for unit,idx in aq[:-1]:
   a,ok=value(idx,64);t+=a*unit;oks.append(ok)
  t=z.simplify(t);ok=z.simplify(z.And(*oks))
  # Infer the static loop offset at row=lane=0. Its paired baseline ordinal is checked across arms.
  off=z.simplify(z.substitute(t,(R,z.BitVecVal(0,32)),(X,z.BitVecVal(0,32)),(S,z.BitVecVal(32,32)))).as_long()//8
  assert off in (0,32,64,96)
  expected=z.SignExt(32,R+X+off)*8
  adm=z.And(R&127==0,z.ULT(X,S),z.ULE(S,1024),z.SignExt(32,R+X+off)==z.SignExt(32,R)+z.ZeroExt(32,X)+off)
  bad=z.And(adm,z.Or(t!=expected,z.Not(ok)));key=bad.sexpr()
  if key not in tested:
   solver=z.Solver();solver.set(timeout=1500);solver.add(bad);res=str(solver.check());assert res=='unsat',(arm,v,off,res)
   tested[key]=len(tested)+1
   Path(args.output,'ir-class-%02d.smt2'%tested[key]).write_text(solver.to_smt2())
  terms.append([i,v,off,tested[key]])
 assert len(terms)==128
 rows.append(dict(arm=arm,stores=terms))
for arm in ['base','mask','wide','split']:run(arm)
seq=lambda r:[s[2] for s in r['stores']]
assert all(seq(r)==seq(rows[0]) for r in rows)
(args.output/'translation.json').write_text(json.dumps(dict(cutpoint='common dstk and aligned signed row',distinct_queries=len(tested),runs=rows),indent=1)+'\n')
print('stores',len(rows)*128,'distinct UNSAT classes',len(tested))
