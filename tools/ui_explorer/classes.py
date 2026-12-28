"""The class a function table belongs to."""
import struct
import res   # puts tools/ on the path
import current_image as ci
B=0x140000000
def class_name(vt):
    """RTTI: the word before a function table leads to the class's type descriptor"""
    try:
        p=struct.unpack('<Q',ci.read(vt-8,8))[0]-B
        if not 0<p<0x3000000: return ''
        t=struct.unpack('<I',ci.read(p+12,4))[0]; n=ci.read(t+16,120).split(b'\0')[0].decode('latin1'); return n[4:].rstrip('@') if n.startswith('.?A') else ''
    except Exception: return ''
