"""Inspect JPEG 2000 SIZ in every saved output, independently of encoder settings."""
import struct

def inspect_siz(buf, size, cinema):
    magic, lsiz, profile, x, y, x0, y0, tw, th, tx, ty, n = struct.unpack_from('>4sHH8IH',buf)
    if magic!=b'\xffO\xffQ' or lsiz!=47 or n!=3:
        raise ValueError('Missing SOC/SIZ markers or incorrect component count')
    samples=buf[42:51]
    if samples!=bytes([11,1,1])*3 or (x0,y0)!=(0,0) or (x,y)!=tuple(size):
        raise ValueError(f'Expected unsigned 12-bit 4:4:4 Flat {size}, got {x,y,x0,y0,samples}')
    if cinema and (profile!=(3 if x==1998 else 4) or (tw,th,tx,ty)!=(x,y,0,0)):
        raise ValueError(f'Unexpected cinema profile or tile grid {profile,tw,th,tx,ty}')
    return dict(width=x,height=y,components=n,bits=12,subsampling='4:4:4',rsiz=profile)
