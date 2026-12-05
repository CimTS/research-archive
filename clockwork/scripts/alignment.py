"""Independent bit-blasted proof with a reduced ordered BDD and concrete controls."""
from functools import lru_cache
from itertools import product
from pathlib import Path
import json
class BDD:
 def __init__(self):
  self.nodes=[(10**6,0,0),(10**6,1,1)]
  self.ids={};self.gate=lru_cache(None)(self.gate)
 def itevar(self,i,a,b):
  if a==b:return a
  v=(i,a,b)
  if v not in self.ids:self.ids[v]=len(self.nodes);self.nodes.append(v)
  return self.ids[v]
 def var(self,i):return self.itevar(i,0,1)
 def gate(self,op,a,b):
  if a<2 and b<2:return {'xor':a^b,'and':a&b,'or':a|b}[op]
  i,j=self.nodes[a][0],self.nodes[b][0];t=min(i,j)
  _,l,h=self.nodes[a];_,m,n=self.nodes[b]
  return self.itevar(t,self.gate(op,l if i==t else a,m if j==t else b),self.gate(op,h if i==t else a,n if j==t else b))
 def add(self,a,b):
  carry=0;out=[]
  for x,y in zip(a,b,strict=True):
   p=self.gate('xor',x,y);out.append(self.gate('xor',p,carry))
   carry=self.gate('or',self.gate('and',x,y),self.gate('and',p,carry))
  return out
 def lit(self,v,w):return [(v>>i)&1 for i in range(w)]
def check(w,k,fixed,lbits,delta):
 # Compare independent narrow and wider ripple-carry computations, for ALL raw bit patterns.
 m=BDD();base=[m.var(2*i) if i>=k else 0 for i in range(w)]
 lane=[m.var(2*i+1) if i<lbits else 0 for i in range(w)]
 def ext(v):return v+[v[-1]]
 def n(o):return m.add(m.add(base,lane),m.lit(o,w))
 def mismatch(x,y):
  v=0
  for a,b in zip(x,y,strict=True):v=m.gate('or',v,m.gate('xor',a,b))
  return v!=0
 dn=mismatch(ext(n(fixed+delta)),m.add(m.add(ext(base),lane+[0]),m.lit(fixed+delta,w+1)))
 pair=mismatch(ext(n(fixed+delta)),m.add(ext(n(fixed)),m.lit(delta,w+1)))
 return dict(width=w,k=k,fixed=fixed,lane_bits=lbits,delta=delta,absolute_counterexample=dn,pair_counterexample=pair,nodes=len(m.nodes))
rows=[]
for w in [4,8,16,32,64,128]:
 for k in sorted({1,min(7,w-1),w-1}):
  top=1<<k
  rows.append(check(w,k,0,k,0))
  rows.append(check(w,k,top//2,max(k-2,0),0 if k==1 else top//4))
  rows.append(check(w,k,0,k,1))
for config in [(32,7,64,5,32),(32,6,32,5,32),(32,7,64,10,32),(32,7,64,5,64),(32,7,64,5,-32)]:rows.append(check(*config))
for r in rows:
 slack=(1<<r['k'])-1
 for o in [r['fixed'],r['fixed']+r['delta']]:assert o>=0
 unsafe=r['fixed']+r['delta']+(1<<r['lane_bits'])-1>slack
 # Absolute test is exact up to the restricted domains sampled here.
 assert r['absolute_counterexample']==unsafe,r
 if not unsafe and r['fixed']+(1<<r['lane_bits'])-1<=slack:assert not r['pair_counterexample']
def signed(v,w):return ((v+(1<<(w-1)))%(1<<w))-(1<<(w-1))
n=0
for w in range(2,9):
 for k in range(w):
  a=1<<k
  for off in range(0,1<<(w-1)):
   bad=any(signed(b+off,w)!=b+off for b in range(-(1<<(w-1)),1<<(w-1),a))
   assert bad==(off>=a);n+=1
import sys
if len(sys.argv) != 2:
 raise SystemExit('usage: alignment.py OUTPUT.json')
Path(sys.argv[1]).write_text(json.dumps(dict(bdd=rows,exhaustive_width_alignment_offset_groups=n),indent=2)+'\n')
print(len(rows),'BDD configurations;',n,'exhaustive groups')
