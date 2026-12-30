# SPDX-License-Identifier: GPL-3.0-or-later
import ctypes as C
import sys
import hashlib
from array import array
from pathlib import Path
import bcstm
# Frozen pipeline is shipped as tools/psmd_pipeline.exe; load only its sibling DLL.
# Source runs use the identical file under source/tools. Never load PATH/CWD.
DLL_PATH = (Path(sys.executable).resolve().parent if getattr(sys, "frozen", False)
            else Path(__file__).resolve().parents[1]/"tools") / "pmd_audio_core.dll"
EXPECTED_SHA256 = "9281b3562b6edf2448fe8296da28def9b47a5acce3492d29df0686912c6cd900"
# A missing, altered, or unsupported binary must never be loaded. Fall back to
# the original Python implementation, not a different decoder or audio policy.
NATIVE_AVAILABLE=False
NATIVE_ERROR=None
kernel=None
try:
    if hashlib.sha256(DLL_PATH.read_bytes()).hexdigest() != EXPECTED_SHA256:
        raise RuntimeError("PMD audio core hash mismatch")
    dll=C.CDLL(str(DLL_PATH))
    dll.pmd_audio_core_abi.restype=C.c_uint32
    if dll.pmd_audio_core_abi()!=1: raise RuntimeError("PMD audio core ABI mismatch")
    kernel=dll.pmd_dsp_decode_chunk
    kernel.argtypes=[C.c_void_p,C.c_size_t,C.c_size_t,C.POINTER(C.c_int16),C.c_size_t,C.POINTER(C.c_int32),C.POINTER(C.c_int32),C.c_void_p,C.c_size_t,C.c_size_t]
    kernel.restype=C.c_int
    NATIVE_AVAILABLE=True
except (OSError,RuntimeError,AttributeError) as exc:
    NATIVE_ERROR=str(exc)
def decode_to_samples(info,should_stop=None):
    if should_stop is not None and should_stop.is_set(): raise InterruptedError("stopped by user")
    if not NATIVE_AVAILABLE or info["codec"]!=2: return bcstm.decode_to_samples(info,should_stop)
    channels=info["channels"]; data=info["data"]; start=info["start_offset"]
    avail=len(data)-start
    last=info.get("interleave_last_block_size") or 0
    fb,spf,block,full,tail=bcstm.layout_bounds(2,info["interleave"],channels,avail,last)
    cap=bcstm.channel_frames(2,info["interleave"],channels,avail,last)
    n=min(info["num_samples"],cap)
    if n<=0: raise bcstm.BCSTMError("no audio data")
    out=array('h',[0])*(n*channels)
    rawptr=C.cast(C.c_char_p(data),C.c_void_p).value
    outptr=C.addressof((C.c_int16*len(out)).from_buffer(out))
    for ch in range(channels):
        h1=C.c_int32(0);h2=C.c_int32(0); coeffs=(C.c_int16*16)(*info["coefs"][ch]); done=0
        while done<n:
            if should_stop is not None and should_stop.is_set(): raise InterruptedError("stopped by user")
            frm=done//14
            if channels==1:
                offset=start+frm*8
                frames=min(4096,(len(data)-offset)//8)
            else:
                fpb=block//8; blk,rem=divmod(frm,fpb)
                if blk<full:
                    offset=start+blk*block*channels+ch*block+rem*8
                    frames=min(4096,fpb-rem)
                else:
                    offset=start+full*block*channels+ch*tail+rem*8
                    frames=min(4096,tail//8-rem)
            if frames<=0 or offset<0 or offset+frames*8>len(data): raise bcstm.BCSTMError("invalid DSP geometry")
            count=min(n-done,frames*14)
            rc=kernel(rawptr+offset,frames*8,count,coeffs,16,C.byref(h1),C.byref(h2),outptr+2*(done*channels+ch),len(out)-done*channels-ch,channels)
            if rc: raise bcstm.BCSTMError("native DSP status %d"%rc)
            done+=count
    if should_stop is not None and should_stop.is_set(): raise InterruptedError("stopped by user")
    return list(out)

