"""Joins clips of the same size into one film. Run by story.py with the Python of the local film studio, which has the video library:
python join_clips.py out.mp4 one.mp4 two.mp4 ..."""
import sys
from fractions import Fraction

import av

out_path, clips = sys.argv[1], sys.argv[2:]
RATE = 48000
with av.open(clips[0]) as first:
    v = first.streams.video[0]
    size, fps = (v.codec_context.width, v.codec_context.height), Fraction(v.average_rate or 24)
with av.open(out_path, "w", format="mp4", options={"movflags": "faststart"}) as out:
    vo = out.add_stream("libx264", rate=fps, options={"crf": "17", "preset": "medium"})
    vo.width, vo.height, vo.pix_fmt = *size, "yuv420p"
    ao = out.add_stream("aac", rate=RATE, layout="stereo")
    ao.bit_rate = 192000
    fifo, frames, samples = av.AudioFifo(), 0, 0

    def sound(last=False):
        global samples
        while (f := fifo.read(1024, partial=last)) is not None:
            f.pts, f.time_base = samples, Fraction(1, RATE)
            samples += f.samples
            out.mux(ao.encode(f))

    def put(f):
        f.pts = None
        fifo.write(f)

    for clip in clips:
        with av.open(clip) as src:
            for f in src.decode(video=0):
                f = f.reformat(width=size[0], height=size[1], format="yuv420p")
                f.pts, f.time_base = frames, 1 / fps
                frames += 1
                out.mux(vo.encode(f))
        end = round(frames / fps * RATE)                             # this clip's sound must end where its picture ends
        have = samples + fifo.samples
        with av.open(clip) as src:
            if src.streams.audio:
                turn = av.AudioResampler(format="fltp", layout="stereo", rate=RATE)
                for f in [*src.decode(audio=0), None]:
                    for g in turn.resample(f):
                        room = end - samples - fifo.samples
                        if room <= 0:
                            break
                        if g.samples > room:
                            cut = av.AudioFrame.from_ndarray(g.to_ndarray()[:, :room], format="fltp", layout="stereo")
                            cut.sample_rate, g = RATE, cut
                        put(g)
        missing = end - samples - fifo.samples
        while missing > 0:                                           # a silent clip, or one whose sound ran short
            n = min(missing, 4096)
            quiet = av.AudioFrame(format="fltp", layout="stereo", samples=n)
            for p in quiet.planes:
                p.update(bytes(p.buffer_size))
            quiet.sample_rate = RATE
            put(quiet)
            missing -= n
        sound()
    sound(last=True)
    out.mux(ao.encode(None))
    out.mux(vo.encode(None))
print(f"{len(clips)} clips, {float(frames / fps):.2f} seconds")
