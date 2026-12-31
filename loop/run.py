"""Render the 30 s, 3840 x 624 dynamic KV locally. See README.md."""
import argparse
from pathlib import Path
import os
import subprocess as sp
import tempfile

import imageio_ffmpeg as ff
import numpy as np

from materials import ART, ROOT, read
from score import N
from renderer import Cycle

DEFAULT = ROOT.parent / "output" / "loop.mp4"


def validate_sources():
    # Verify that the transparent logo, paper and final artwork belong together.
    text = read(ART / "KV_Title.png")
    bg = read(ART / "kv_NoTitle.png")
    full = read(ART / "1230晚-kv全屏净版.png")
    if text.shape != (2496,15360,4) or full.shape[:2]!=text.shape[:2] or bg.shape[:2]!=text.shape[:2]:
        raise ValueError("Expected a 15360 x 2496 artwork set with an RGBA title layer.")
    for top in range(0,2496,96):
        band = slice(top,top+96)
        alpha = text[band,:,3:].astype("f")/255
        check = np.rint(bg[band,:,:3]*(1-alpha)+text[band,:,:3]*alpha)
        if not np.array_equal(check,full[band,:,:3]):
            raise ValueError("The two input layers do not match the full artwork. Check all three assets.")


def encoder(target,qp):
    return [ff.get_ffmpeg_exe(),'-hide_banner','-loglevel','error','-nostdin','-xerror','-y','-f','rawvideo','-s','3840x624','-pix_fmt','bgr24','-framerate','25','-i','pipe:0',
        '-an','-filter_threads','3','-vf','scale=out_color_matrix=bt709:out_range=tv:flags=lanczos+accurate_rnd+full_chroma_int,format=yuv420p,setsar=1',
        '-c:v','libx264','-threads:v','6','-preset','fast','-qp',str(qp),'-g','250','-force_key_frames','29.96',
        '-x264-params','scenecut=0:open-gop=0:aq-mode=0:ipratio=1:pbratio=1:threads=6',
        '-bsf:v','h264_metadata=video_full_range_flag=0:colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1',
        '-color_range','tv','-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709','-video_track_timescale','12800','-movflags','+faststart',str(target)]


def colour(p):
    return p[452:594,1344:1347,:].astype(np.float32)
def side(p):
    u=np.float32([1/3,.5,2/3])[None,:,None]
    return p[452:594,1342:1343]*(1-u)+p[452:594,1348:1349]*u
def render(dst):
    m=Cycle()
    pigment=np.float32([100,24,9])
    base=side(m.art)
    ink=colour(m.art)
    transmission=np.clip((ink[:,:,2:]-pigment[2])/(base[:,:,2:]-pigment[2]).clip(1),0,1)
    anchor=pigment+transmission*(base-pigment)
    def mix(line):
        nbr=side(line)
        d=nbr-base
        ratio=np.clip((d[:,:,0:1]-2.)/(218-base[:,:,0:1]).clip(15),0.,1.)
        ratio=ratio**2*(3.-2*ratio)
        return np.uint8(np.rint(ink+transmission*d+ratio*(anchor-ink)).clip(0,255))
    assert np.array_equal(mix(m.art),ink)
    with sp.Popen(encoder(dst,10),stdin=sp.PIPE) as enc:
        for f in range(N):
            b=m.frame(f)
            assert m.ctx.error=='GL_NO_ERROR'
            if f in (0,N-1):assert np.array_equal(b,m.art)
            if f%25==0:assert np.array_equal(b[m.lock],m.art[m.lock])
            b[452:594,1344:1347]=mix(b)
            if f in (0,N-1):assert np.array_equal(b,m.art)
            if f in (0,37,145,223,247,259,425,749):
                assert np.array_equal(b[80:435,1704:2129],m.art[80:435,1704:2129])
                print('checked',f,flush=True)
            enc.stdin.write(b.data)
        enc.stdin.close()
        assert enc.wait()==0


def tag(source,dest):
    # Keep both the MP4 colr atom and the H.264 VUI tagged as limited-range BT.709.
    sp.run([ff.get_ffmpeg_exe(),"-v","error","-xerror","-nostdin","-y","-i",str(source),
        "-map","0:v:0","-an","-c:v","copy","-bsf:v",
        "h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1:video_full_range_flag=0",
        "-color_range","tv","-colorspace","bt709","-color_primaries","bt709","-color_trc","bt709",
        "-video_track_timescale","12800","-movflags","+faststart+write_colr",str(dest)],check=True)


def frame_hashes(video):
    cmd=[ff.get_ffmpeg_exe(),"-hide_banner","-v","error","-nostdin","-xerror","-i",str(video),
         "-map","0:v:0","-fps_mode","passthrough","-pix_fmt","yuv420p","-f","framehash","pipe:1"]
    raw=sp.check_output(cmd).decode("ascii")
    hashes=[]
    for line in raw.splitlines():
        if line.startswith("#"):
            continue
        _,_,pts,duration,n,digest=(s.strip() for s in line.split(","))
        if (int(pts),int(duration),int(n)) != (len(hashes),1,3840*624*3//2):
            raise ValueError(f"Unexpected timing or size at frame {len(hashes)}")
        hashes.append(digest)
    if len(hashes)!=N or hashes[0]!=hashes[-1]:
        raise ValueError("The 750-frame loop did not close.")
    return hashes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,default=DEFAULT,help="Destination MP4 path")
    parser.add_argument("--reference",type=Path,help="Compare all decoded frames with this MP4")
    args = parser.parse_args()
    dest = args.output.resolve()
    if dest.suffix.lower()!=".mp4" or (args.reference and args.reference.resolve()==dest):
        parser.error("Choose an MP4 output separate from the reference.")
    if args.reference and not args.reference.is_file():
        parser.error("Reference MP4 was not found.")
    validate_sources()
    print("Artwork verified. Preparing the 30-second loop.",flush=True)
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent,prefix="kv-loop-") as name:
        raw = Path(name)/"raw.mp4"
        finished = Path(name)/"loop.mp4"
        render(raw)
        tag(raw,finished)
        hashes = frame_hashes(finished)
        print("750 frames decoded. Frame 749 matches frame 0.")
        os.replace(finished,dest)
    print("Saved",dest)
    if args.reference:
        other=frame_hashes(args.reference)
        differences=[i for i,(a,b) in enumerate(zip(hashes,other)) if a!=b]
        if differences:
            raise SystemExit(f"{len(differences)} frames differ from the reference, first at {differences[0]}.")
        print("Reference matched on all 750 decoded YUV frames.")


if __name__ == "__main__":
    main()
