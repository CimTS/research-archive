"""Check the two captured passes against the actual stores, matching by CFG order and store ordinal."""
from pathlib import Path
import subprocess as p,re,collections as co,json,sys
W=r'%[-\w.$]+'
def parse(txt):
 blocks=[[]];names=['ENTRY']
 for l in txt.splitlines()[1:]:
  if re.match(r'^[-\w.$]+:',l):
   names.append(l.split(':',1)[0]);blocks.append([])
  elif l.startswith('  '):blocks[-1].append(l.strip())
 ids={x:i for i,x in enumerate(names)}
 edges=[set() for b in blocks];defs={};stores=[];order={}
 for i,b in enumerate(blocks):
  for j,l in enumerate(b):
   for n in re.findall(r'label %([-\w.$]+)',l):edges[i].add(ids[n])
   m=re.match('('+W+') = (.*)',l)
   if m:defs[m[1]]=m[2];order[m[1]]=(i,j)
   if m:=re.search(r'^store (?:float|<2 x float>|i64) .*?, ptr addrspace\(1\) ('+W+r'), align (\d+)',l):stores.append((i,j,m[1],m[2],l))
 return blocks,names,edges,defs,stores,order
def read(path):
 txt=p.check_output(['zstdcat',path],text=True)
 parts=re.split(r'^\*\*\* IR Dump [^\n]*\n',txt,flags=re.M)[1:]
 return [x for x in parts if 'define ' in x]
def signature(v,defs,locations,names,depth=100):
  # Match pre/post SSA expressions modulo LLVM renumbering, stopping at corresponding loop PHIs.
  # Identical CFG and entry args are checked by the caller.
  if v not in defs: return '@bb'+str(names.index(v[1:])) if v[1:] in names else v
  rhs=defs[v];i,j=locations[v]
  if rhs.startswith('phi '):return 'PHI'+str((i,j,rhs.split()[1]))
  assert depth>0
  return re.sub(W,lambda m:signature(m[0],defs,locations,names,depth-1),rhs)
def verify(path,historical=False):
 pre,post=read(path)
 b0,n0,e0,d0,s0,o0=parse(pre);b,n,e,d,s,o=parse(post)
 assert e0==e and len(s0)==len(s) and [a[0] for a in s0]==[a[0] for a in s]
 pred=[set() for _ in b]
 for i,v in enumerate(e):
  for j in v:pred[j].add(i)
 # Classical dominance for reachable blocks, encoded as bitsets.
 reach={0};q=[0]
 while q:
  for child in e[q.pop()]-reach:reach.add(child);q.append(child)
 allbits=sum(1<<k for k in reach)
 dom=[allbits]*len(b);dom[0]=1
 change=True
 while change:
  change=False
  for i in range(1,len(b)):
   if i not in reach:continue
   val=allbits
   for a in pred[i]&reach:val &=dom[a]
   val|=1<<i
   if val!=dom[i]:dom[i]=val;change=True
 def dominates(a,c):return a[1]<c[1] if a[0]==c[0] else bool(dom[c[0]]&(1<<a[0]))
 gp=r'getelementptr inbounds(?: nuw)? \[8 x i8\], ptr addrspace\(1\) ('+W+r'), i64 ([-%\w.$]+)'
 matches=[]
 for t,(_,_,v,al,line) in enumerate(s):
  z=re.fullmatch(gp,d.get(v,''))
  if not z or z[2]!='32':continue
  old=re.fullmatch(gp,d0.get(s0[t][2],''));assert old
  if old[2]=='32':continue
  prev=[j for j,ss in enumerate(s[:t]) if ss[2]==z[1] and dominates(ss,s[t])]
  assert len(prev)==1,(v,prev)
  u=prev[0];p0=s0[u][2];basis=re.fullmatch(gp,d0[p0]);assert basis and old[1]==basis[1]
  i0,i1=basis[2],old[2]
  assert dominates(s0[u],s0[t])
  if historical:
   postbasis=re.fullmatch(gp,d[z[1]]);assert postbasis
   assert signature(p0,d0,o0,n0)==signature(z[1],d,o,n)
   ib=re.fullmatch('sext i32 ('+W+') to i64',d0[i0])[1]
   ic=re.fullmatch('sext i32 ('+W+') to i64',d0[i1])[1]
   assert d0[ic]=='add i32 '+ib+', 32'
   ab=re.fullmatch('add i32 ('+W+'), ('+W+')',d0[ib]);assert ab
   row,lane=ab.groups()
   lane_def=re.fullmatch('and i32 ('+W+'), 31',d0[lane]);assert lane_def and '@llvm.amdgcn.workitem.id.x()' in d0[lane_def[1]]
   if d0[row].startswith('or disjoint'):
    row=re.fullmatch('or disjoint i32 ('+W+'), 64',d0[row])[1]
   assert re.fullmatch('shl i32 '+W+', 7',d0[row])

  # Trace to the fork in the actual old expression. Allow the identical-index +32 representation.
  def tree(v,depth=4):
   if depth==0 or v not in d0:return v
   line=d0[v]
   return re.sub(W,lambda m:'('+tree(m[0],depth-1)+')',line)
  args=[tree(y,4) for y in (i0,i1)]
  matches.append(dict(candidate_block=n[s[t][0]],basis_block=n[s[u][0]],old_candidate=old[0],old_basis=basis[0],new_candidate=d[v],basis_store=s[u][4],candidate_store=line,old_indices=args,dominates=True))
 return dict(nblocks=len(b),reachable=len(reach),store_count=len(s),rewrites=len(matches),sites=matches,pre_sext=pre.count(' = sext i32 '),post_sext=post.count(' = sext i32 '))
if __name__=='__main__':
 import argparse
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('dump',help='Zstandard-compressed, single F-kernel before/after Nary text')
 parser.add_argument('output',type=Path)
 parser.add_argument('--historical-bound',action='store_true',help='Check the exact 64 historical bounded sites')
 args=parser.parse_args()
 result=verify(args.dump,args.historical_bound)
 if args.historical_bound:assert result['rewrites']==64
 args.output.write_text(json.dumps(result,indent=2)+'\n')
