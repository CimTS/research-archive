import subprocess as sp,re,json,hashlib,sys
from collections import Counter
from pathlib import Path
import os
tool=Path(os.environ['LLVM_BIN']).resolve()
for arm in sys.argv[1:]:
 d=Path(arm).resolve()
 obj=next(d.glob('*gfx1201.o'))
 def out(name,args):
  with (d/name).open('w') as f:sp.run([tool/args[0],*args[1:],obj],stdout=f,check=True)
 out('unit.s',['llvm-objdump','-d','--no-show-raw-insn'])
 out('elf.txt',['llvm-readobj','--symbols','--notes'])
 elf=(d/'elf.txt').read_text()
 notes=elf.split('amdhsa.kernels:',1)[1].split('\n...',1)[0]
 meta=[]
 for block in re.split(r'^  - ',notes,flags=re.M)[1:]:
  record={}
  for key,value in re.findall(r'^    (\.[a-z_]+):\s*([^\s]+)\s*$',block,re.M):
   record[key]=int(value) if value.isdecimal() else value
  if '.name' in record:meta.append(record)
 assert meta, 'No AMD kernel records in the LLVM readobj notes' 
 rows={};lines=(d/'unit.s').read_text().splitlines()
 for md in meta:
  n=md['.name']
  if 'flash_attn_ext_f16' not in n:continue
  sy=next(bl for bl in re.findall(r'  Symbol \{(.*?)\n  \}',elf,re.S) if 'Name: '+n+' (' in bl)
  size=int(re.search('Size: (\\d+)',sy)[1]);start=int(re.search('Value: (0x[0-9a-fA-F]+)',sy)[1],16)
  c=Counter();ex=0; code=[];on=False
  for l in lines:
   if re.match(r'^[\da-f]+ <',l):on='<'+n+'>:' in l;continue
   if not on:continue
   m=re.match(r'^\s+([a-z_][\w.]*)\s*(.*?)\s*//\s*([0-9a-fA-F]+):\s*(.*)',l)
   if not m:continue
   if not start<=int(m[3],16)<start+size:continue
   c[m[1]]+=1;ex+=bool(re.search(r'\bexec(?:_lo|_hi)?\b',m[2]) or 'exec' in m[1]);code.append(m[4].strip())
  short='F' if 'Li2ELb0E' in n else 'T'
  assert short not in rows and sum(c.values())>4000,(short,n,sum(c.values()))
  rows[short]=dict(symbol=n,bytes=size,instructions=sum(c.values()),exec_mentions=ex,saveexec=sum(v for k,v in c.items() if 'saveexec' in k),scratch=sum(v for k,v in c.items() if k.startswith('scratch_')),wait=sum(v for k,v in c.items() if k.startswith('s_wait')),delay=c['s_delay_alu'],carry=sum(v for k,v in c.items() if k.startswith('v_add_co_u32')),carry_in=sum(v for k,v in c.items() if k.startswith('v_add_co_ci_u32')),wmma=sum(v for k,v in c.items() if k.startswith('v_wmma')),text_sha256=hashlib.sha256('\n'.join(code).encode()).hexdigest(),**{k:md.get('.'+k) for k in ['sgpr_count','vgpr_count','vgpr_spill_count','sgpr_spill_count','private_segment_fixed_size','group_segment_fixed_size','wavefront_size','max_flat_workgroup_size']})
 (d/'metrics.json').write_text(json.dumps(rows,indent=2)+'\n')
 print(arm,{k:v for k,v in rows['F'].items() if k not in ('symbol','text_sha256')},flush=True)
