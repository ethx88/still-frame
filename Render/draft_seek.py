"""Conservative, bounded decoder-entry proof for an experimental draft."""
from fractions import Fraction
import json
import re
import subprocess

PREFIX = ["-protocol_whitelist", "file"]
MAX_PACKET_BYTES = 8 * 1024 * 1024


def eligible_cut_pattern(cut_count, first_start, source):
    """Keep the existing one-cut path; experiment only on later, heavier drafts."""
    if cut_count == 1:
        return first_start >= 20
    if not 2 <= cut_count <= 8 or first_start < 40:
        return False
    try:
        # Use average, not nominal cadence: variable and static recordings can
        # advertise a high nominal rate but require decoding fewer frames.
        area = source["width"] * source["height"]
        cadence = Fraction(source["avg_frame_rate"])
        return area >= 1920 * 1080 and cadence >= Fraction(30000, 1001)
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        return False


def seek_args(seek):
    return ["-seek_timestamp", "1", "-ss", str(seek), "-noaccurate_seek"]


def idr_avc1(path, packet, stream):
    # Classic avc1 with length-prefixed NAL units and out-of-band SPS/PPS.
    extra = stream["extradata"].splitlines()
    line = next(s for s in extra if s.startswith("00000000: "))
    head = bytes.fromhex(line.split(": ", 1)[1].split("  ", 1)[0])
    if len(head) < 6 or head[0] != 1 or head[4] & 3 != 3 or head[5] & 31 == 0:
        return False
    pos, size = int(packet["pos"]), int(packet["size"])
    if pos < 0 or not 5 <= size <= MAX_PACKET_BYTES or pos+size > path.stat().st_size:
        return False
    with path.open("rb") as f:
        f.seek(pos)
        data = f.read(size)
    if len(data) != size:
        return False
    i, idr = 0, False
    while i+4 < len(data):
        n = int.from_bytes(data[i:i+4], "big")
        if n <= 0 or i+4+n > len(data):
            return False
        nal = data[i+4] & 31
        if nal in (1,2,3,4,19,20,21):
            return False
        idr |= nal == 5
        i += 4+n
    return idr and i == size


def verified(binary, path, seek):
    try:
        cmd = [binary("ffprobe"), "-v", "error", *PREFIX, "-select_streams", "v:0",
               "-read_intervals", f"{seek}%+#1", "-show_packets", "-show_streams",
               "-show_format", "-show_data", "-show_entries",
               "packet=pts,pos,size,flags:stream=codec_tag_string,time_base,start_pts,extradata:"
               "format=format_name,start_time", "-of", "json", str(path)]
        result = json.loads(subprocess.check_output(cmd, timeout=3, stderr=subprocess.DEVNULL))
        container = result["format"]
        stream, = result["streams"]
        packet, = result["packets"]
        scale = Fraction(stream["time_base"])
        pts = int(packet["pts"])
        if ("mov" not in container["format_name"].split(",") or
                Fraction(container["start_time"]) != 0 or int(stream["start_pts"]) != 0 or
                stream["codec_tag_string"] != "avc1" or not 0 < scale <= 1 or
                not 0 <= pts * scale <= seek or seek-pts*scale > 12 or
                not packet["flags"].startswith("K") or not idr_avc1(path,packet,stream)):
            return False

        # Demux flags alone are not proof: decode a first frame using the same
        # input options as the render and check the exact integer source clock.
        cmd = [binary("ffmpeg"), "-v", "info", "-nostdin", "-copyts", "-xerror",
               *seek_args(seek), *PREFIX, "-i", str(path), "-map", "0:v:0",
               "-vf", "showinfo", "-frames:v", "1", "-an", "-f", "null", "-"]
        decoded = subprocess.run(cmd, check=True, timeout=4, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        clock = re.search(rb"config in time_base:\s*(\d+/\d+)", decoded.stderr)
        frame = re.search(rb"\bn:\s*0\s+pts:\s*(-?\d+).*?\biskey:1\s+type:I\b", decoded.stderr)
        return (clock is not None and frame is not None and
                int(frame[1])*Fraction(clock[1].decode("ascii")) == pts*scale)
    except (OSError, ValueError, TypeError, OverflowError, KeyError, StopIteration, subprocess.SubprocessError):
        return False
