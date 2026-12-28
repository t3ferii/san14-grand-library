"""The screen states of the original and the function each is entered by."""
import struct
def states(_,read):
    import res; out=[]
    for line in res.graph():
        c=line.split('\t')
        try: vt=int(c[1],16)
        except (ValueError,IndexError): continue
        out.append((c[0],struct.unpack('<Q',read(vt+8,8))[0]-0x140000000))
    return out
