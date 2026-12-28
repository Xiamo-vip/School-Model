"""Local Windows smoke test. Compile small SM5 entry points; no device or window created."""
import ctypes as c,sys,hashlib,json,platform
from pathlib import Path
V=Path(__file__).resolve().parent.parent;src=V/'Game/Engine'
assert sys.platform=='win32'
lib=c.WinDLL('d3dcompiler_47.dll',winmode=0x800)
ptr=c.c_void_p;uint=c.c_uint;string=c.c_char_p
compiler=lib.D3DCompile
compiler.argtypes=[ptr,c.c_size_t,string,ptr,ptr,string,string,uint,uint,c.POINTER(ptr),c.POINTER(ptr)]
compiler.restype=c.c_long
def blob(b):
    if not b.value:return b''
    table=c.cast(b,c.POINTER(c.POINTER(ptr)))[0]
    read=c.WINFUNCTYPE(ptr,ptr)(table[3])
    size=c.WINFUNCTYPE(c.c_size_t,ptr)(table[4])
    release=c.WINFUNCTYPE(uint,ptr)(table[2])
    try:return c.string_at(read(b),size(b))
    finally:release(b)
raw=(src/'V20Foliage.hlsl').read_bytes();smoke=(src/'ShaderCheck.hlsl').read_bytes()
prog=smoke.replace(b'#include "V20Foliage.hlsl"',raw)
arrays=V/'Game/TexturesDX'
libdx=(arrays/'Sampling.hlsl').read_bytes();testdx=(arrays/'Check.hlsl').read_bytes()
progdx=testdx.replace(b'#include "Sampling.hlsl"',libdx.replace(b'#include "../Engine/V20Foliage.hlsl"',raw))
r={'arrays':{name:hashlib.sha256(value).hexdigest() for name,value in [('Sampling.hlsl',libdx),('Check.hlsl',testdx),('ShaderCheck.hlsl',smoke)]},'version':platform.platform(),'compiler':'D3DCompile / d3dcompiler_47.dll, SM5 strict + warnings as errors','sha256':hashlib.sha256(raw).hexdigest(),'tests':[]}
for name,profile in [('TestVertex','vs_5_0'),('TestLeaf','ps_5_0'),('TestBillboard','ps_5_0'),('TestCalibrated','vs_5_0'),('ArrayBlade','ps_5_0'),('ArrayView','ps_5_0')]:
    if name.startswith('Array'):prog=progdx
    obj=ptr();err=ptr()
    hr=compiler(prog,len(prog),b'ShaderCheck.hlsl',None,None,name.encode(),profile.encode(),(1<<11)|(1<<18),0,c.byref(obj),c.byref(err))
    msg=blob(err).rstrip(b'\0').decode('utf8','replace');binary=blob(obj)
    if hr<0 or not binary.startswith(b'DXBC'):raise RuntimeError(f'{hr} {msg}')
    print(name,profile,'OK',len(binary),msg)
    r['tests'].append({'entry':name,'profile':profile,'compiled_bytes':len(binary),'sha256':hashlib.sha256(binary).hexdigest(),'log':msg})
p=V/'Reports/HLSL.json'
if not p.exists():p.write_text(json.dumps(r,indent=1),'utf8')
elif '--refresh' in sys.argv:
    import os,time,shutil
    bak=V.parent/'work/v20/bak';bak.mkdir(parents=True,exist_ok=True);shutil.copy2(p,bak/('shader.'+str(time.time_ns())+'.json'))
    q=p.with_suffix('.writing');q.write_text(json.dumps(r,indent=1),'utf8');os.replace(q,p)
else:
    old=json.loads(p.read_bytes())
    assert old['sha256']==r['sha256'] and old['arrays']==r['arrays'] and len(old['tests'])==len(r['tests']), 'Shader changed since last report'
print('SHADER_SMOKE_OK')
