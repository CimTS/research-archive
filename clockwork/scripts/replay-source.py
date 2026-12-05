"""Prepare and compile one archived gfx1201 source arm in a fresh external output directory."""
import argparse
from pathlib import Path
import csv
import os
import shlex
import subprocess

archive = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
arms = ['base', 'mask', 'wide', 'split', 'wrap-control', 'up-base', 'up-mask', 'up-wide', 'up-split']
parser.add_argument('arm', choices=arms)
parser.add_argument('source', type=Path, help='Prepared historical r281 or pinned upstream source')
parser.add_argument('output', type=Path, help='New external output directory')
parser.add_argument('--trace', action='store_true', help='Capture Nary before/after for F')
parser.add_argument('--plan', action='store_true', help='Print compiler command without preparing or compiling')
args = parser.parse_args()
source = args.source.resolve()
out = args.output.resolve()
if out == archive or archive in out.parents:
    parser.error('Use an external output directory')
tool = Path(os.environ['LLVM_BIN']).resolve()
sdk = Path(os.environ['HIP_SDK']).resolve()
device_libs = tool.parent / 'amdgcn/bitcode'
upstream = args.arm.startswith('up-')
unit_name = ('fattn-mma-f16-instance-f16-f16-ncols1_32-ncols2_2.cu' if upstream else
             'fattn-mma-f16-instance-ncols1_32-ncols2_2-dkq256-dv256.cu')
cuda = Path('ggml/src/ggml-cuda')
header = cuda / 'fattn-mma-f16.cuh'
unit = cuda / 'template-instances' / unit_name
overlay = out / 'overlay'
tu = (overlay if upstream or args.arm not in ('base', 'wrap-control') else source) / unit
cmd = [str(tool/'clang++'), '-x', 'hip', '--offload-arch=gfx1201', '--offload-device-only',
       f'--hip-path={sdk}', f'--rocm-path={sdk}', f'--hip-device-lib-path={device_libs}',
       '-O3', '-DNDEBUG', '-fPIC', '-std=c++17', '-DGGML_USE_HIP', '-DGGML_BACKEND_DL',
       '-DGGML_SHARED', '-DGGML_BACKEND_BUILD', '-Wno-pass-failed', '-I'+str(sdk/'include'),
       '-I'+str(source/'ggml/include'), '-I'+str(source/'ggml/src'), '-I'+str(source/cuda),
       '-save-temps=obj', '-c', str(tu), '-o', 'unit.o']
if args.arm == 'wrap-control':
    cmd.append('-fwrapv')
if args.trace or args.arm == 'wrap-control':
    with (archive/'evidence/c3a-kernels.csv').open() as f:
        symbol = next(r['symbol'] for r in csv.DictReader(f) if r['arm']==args.arm and r['kernel']=='F')
    cmd.extend(['-mllvm', '-filter-print-funcs='+symbol, '-mllvm', '-print-before=nary-reassociate',
                '-mllvm', '-print-after=nary-reassociate'])
print(shlex.join(cmd), flush=True)
if args.plan:
    raise SystemExit()
out.mkdir(parents=True, exist_ok=False)
if tu.is_relative_to(overlay):
    tu.parent.mkdir(parents=True)
    (overlay/header).write_bytes((source/header).read_bytes())
    data = (source/unit).read_bytes()
    if upstream:
        selected = [s for s in data.decode().splitlines() if s.startswith('#include') or
                    s.startswith('DECL_FATTN_MMA_F16_CASE(256, 256, 32, 2,')]
        if len(selected)!=2:
            raise ValueError('Unexpected upstream declaration')
        data = ('\n'.join(selected)+'\n').encode()
    tu.write_bytes(data)
    if args.arm != 'up-base':
        delta = archive/'fixtures/source-deltas'/(args.arm+'.diff')
        subprocess.run(['git','apply','--no-index',str(delta)],cwd=overlay,check=True)
with (out/'compiler.stderr').open('w') as log:
    subprocess.run(cmd,cwd=out,stderr=log,check=True,env={**os.environ,'LC_ALL':'C'})
