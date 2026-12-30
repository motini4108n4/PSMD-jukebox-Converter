import sys, random, threading, ctypes as C
from pathlib import Path
w=Path(__file__).parent
sys.path.insert(0,str(w.parent/'src'))
import bcstm,native_bcstm as native
r=random.Random(12345)
cases=0
for channels in [1,2]:
 for interleave in [8,16,32,8192]:
  for full,tail in [(1,0),(2,8),(0,8),(3,16)]:
   if channels==1:data=bytes(r.randrange(256) for _ in range(8*5))
   else:data=bytes(r.randrange(256) for _ in range((full*interleave+min(tail,interleave))*channels))
   cap=bcstm.channel_frames(2,interleave,channels,len(data),tail)
   for n in [1,13,14,15,cap,cap-1]:
    if n<1 or cap<1:continue
    info={'codec':2,'channels':channels,'data':data,'start_offset':0,'num_samples':n,'coefs':[[r.randrange(-32768,32768) for _ in range(16)] for _ in range(channels)],'interleave':interleave,'interleave_last_block_size':tail}
    a=bcstm.decode_to_samples(info);b=native.decode_to_samples(info)
    assert a==b,(channels,interleave,full,tail,n)
    cases+=1
q=threading.Event();q.set()
try:native.decode_to_samples(info,q)
except InterruptedError:pass
else:raise AssertionError('cancel ignored')
h1=C.c_int32(0);h2=C.c_int32(0);co=(C.c_int16*16)(*([0]*16));src=C.create_string_buffer(b'\xff\x87\x87\x87\x87\x87\x87\x87');dst=(C.c_int16*28)()
f=native.kernel
assert f(C.addressof(src),2,14,co,16,C.byref(h1),C.byref(h2),C.addressof(dst),28,2)==2
assert f(C.addressof(src),8,14,co,16,C.byref(h1),C.byref(h2),C.addressof(dst),25,2)==2
assert f(C.addressof(src),8,14,co,15,C.byref(h1),C.byref(h2),C.addressof(dst),28,2)==1
assert f(C.addressof(src),8,14,co,16,C.byref(h1),C.byref(h2),C.addressof(dst),28,2)==0
assert list(dst)[::2]==[-32768,32767]*7
print('synthetic oracle matches',cases,'cancel, bounds/coef_count/stride, signed extrema PASS')

# PCM codecs stay on the pre-existing Python path and retain list type.
for codec in (0,1):
    data=bytes(range(64)); info=dict(codec=codec,channels=2,data=data,start_offset=0,num_samples=16,coefs=[[0]*16]*2,interleave=8,interleave_last_block_size=0)
    orig=bcstm.decode_to_samples(info); new=native.decode_to_samples(info)
    assert isinstance(new,list) and orig==new
print('PCM fallback + public list return: PASS')
