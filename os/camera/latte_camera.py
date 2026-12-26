"""Mi Pad 2 cameras: pictures from the Atom ISP with exposure, colour and focus handled here.

The ISP driver has no automatics, so a small copy of the picture is measured a few
times a second and the sensor and the ISP are adjusted to it.
"""
import errno
import fcntl
import glob
import os
import struct
import time

import gi

gi.require_version("Gst", "1.0")
from gi.repository import Gst

VIDIOC_S_INPUT = 0xC0045627
VIDIOC_S_CTRL = 0xC008561C
VIDIOC_G_CTRL = 0xC008561B
CID_EXPOSURE, CID_VBLANK, CID_GAIN = 0x00980911, 0x009E0901, 0x009E0903
CID_FOCUS = 0x009A090A
S_BLACK_LEVEL = 0x40000000 | 24 << 16 | ord("v") << 8 | 196
S_WHITE_BALANCE = 0x40000000 | 20 << 16 | ord("v") << 8 | 208
# 1x and largest useful gain, lines of a full frame, extra lines allowed in the dark, black level
SENSORS = {
    "ov5693": dict(input=0, unity=16, gain=127, lines=2070, blank=134, extra=2000, black=1536),
    "t4ka3": dict(input=1, unity=128, gain=1500, lines=2486, blank=32, extra=2400, black=4096),
}
STAT_W, STAT_H = 64, 48


def subdevices():
    found = {}
    for path in glob.glob("/sys/class/video4linux/v4l-subdev*"):
        name = open(path + "/name").read().split()[0]
        found[name] = "/dev/" + os.path.basename(path)
    return found


def video_node():
    for path in glob.glob("/sys/class/video4linux/video*"):
        if "ATOMISP" in open(path + "/name").read():
            return "/dev/" + os.path.basename(path)
    return None


class Automatics:
    """Exposure and white balance for one sensor."""

    def __init__(self, sensor, node):
        self.spec = SENSORS[sensor]
        self.fd = os.open(node, os.O_RDWR | os.O_CLOEXEC)
        self.level = float(self.spec["lines"]) * 4  # exposure lines x gain
        self.red = self.blue = 1.6
        self.isp = None
        self.steady = 0
        self.apply_exposure()

    def close(self):
        os.close(self.fd)

    def control(self, cid, value):
        try:
            fcntl.ioctl(self.fd, VIDIOC_S_CTRL, struct.pack("Ii", cid, int(value)))
        except OSError:
            pass

    def apply_exposure(self):
        s = self.spec
        # Longer exposure first, then gain: less noise
        lines = min(self.level, s["lines"] + s["extra"])
        gain = min(max(self.level / lines, 1.0), s["gain"] / s["unity"])
        self.control(CID_VBLANK, s["blank"] + max(0, lines - s["lines"]))
        self.control(CID_EXPOSURE, lines)
        self.control(CID_GAIN, round(gain * s["unity"]))

    def apply_colour(self):
        if self.isp is None:
            return
        one = 1 << 13  # 3 integer bits
        black = self.spec["black"]
        try:
            fcntl.ioctl(self.isp, S_BLACK_LEVEL, struct.pack("5I2H", 1, black, black, black, black, 0, 63))
            fcntl.ioctl(self.isp, S_WHITE_BALANCE,
                        struct.pack("5I", 3, one, int(self.red * one), int(self.blue * one), one))
        except OSError as error:
            print("ISP colour settings:", error)
            self.isp = None

    def measure(self, rgb):
        """Adjust to a small RGB picture."""
        reds, greens, blues = rgb[0::3], rgb[1::3], rgb[2::3]
        count = len(greens)
        lumas = [(3 * r + 6 * g + b) // 10 for r, g, b in zip(reds, greens, blues)]
        mean = sum(lumas) / count
        burnt = sum(1 for v in lumas if v > 245) / count
        target = 105 if burnt < 0.04 else 85
        ratio = target / max(mean, 4)
        if abs(ratio - 1) > 0.08:
            self.level *= max(0.4, min(2.5, ratio ** 1.6)) ** 0.7
            top = (self.spec["lines"] + self.spec["extra"]) * self.spec["gain"] / self.spec["unity"]
            self.level = max(8.0, min(top, self.level))
            self.apply_exposure()
        # Grey world over the parts that are neither dark nor burnt out
        used = [(r, g, b) for r, g, b in zip(reds, greens, blues) if 25 < g < 235 and r < 245 and b < 245]
        if len(used) > count // 20:
            r, g, b = (sum(p[i] for p in used) / len(used) for i in range(3))
            self.red = max(0.6, min(4.0, self.red * (g / max(r, 1)) ** 0.8))
            self.blue = max(0.6, min(4.0, self.blue * (g / max(b, 1)) ** 0.8))
            self.apply_colour()
        self.mean = mean
        return mean


def open_node(node, wait=1.5):
    """The driver takes one user at a time, and a late frame of the last pipeline still counts as one."""
    end = time.monotonic() + wait
    while True:
        try:
            return os.open(node, os.O_RDWR | os.O_CLOEXEC)
        except OSError as error:
            if error.errno != errno.EBUSY or time.monotonic() > end:
                raise
        time.sleep(0.05)


class Camera:
    """One running pipeline. `sink` is a GStreamer description of what shows the preview."""

    def __init__(self, sensor, sink, width=1280, height=960, on_stats=None):
        Gst.init(None)
        nodes = subdevices()
        self.sensor = sensor
        self.on_stats = on_stats
        self.auto = Automatics(sensor, nodes[sensor])
        node = video_node()
        # The input stays selected after closing, and GStreamer cannot pick it by itself
        fd = open_node(node)
        fcntl.ioctl(fd, VIDIOC_S_INPUT, struct.pack("i", SENSORS[sensor]["input"]))
        os.close(fd)
        self.pipeline = Gst.parse_launch(
            f"v4l2src name=src device={node} ! video/x-raw,format=NV12,width={width},height={height} ! tee name=t "
            f"t. ! queue max-size-buffers=1 leaky=downstream ! {sink} "
            f"t. ! queue name=few max-size-buffers=1 leaky=downstream "
            f"! videoscale method=nearest-neighbour ! video/x-raw,width={STAT_W},height={STAT_H} ! videoconvert "
            f"! video/x-raw,format=RGB ! appsink name=stats emit-signals=true max-buffers=1 drop=true sync=false "
            f"t. ! queue max-size-buffers=1 leaky=downstream ! appsink name=frames max-buffers=1 drop=true sync=false")
        self.source = self.pipeline.get_by_name("src")
        self.frames = self.pipeline.get_by_name("frames")
        self.count = 0
        self.pipeline.get_by_name("few").get_static_pad("sink").add_probe(Gst.PadProbeType.BUFFER, self._thin_out)
        self.pipeline.get_by_name("stats").connect("new-sample", self._stats)

    def _thin_out(self, _pad, _info):
        self.count += 1
        return Gst.PadProbeReturn.OK if self.count % 5 == 0 else Gst.PadProbeReturn.DROP

    def _stats(self, sink):
        sample = sink.emit("pull-sample")
        if self.auto.isp is None:
            fd = self.source.get_property("device-fd")
            if fd >= 0:
                self.auto.isp = fd
        self.auto.measure(sample.get_buffer().extract_dup(0, sample.get_buffer().get_size()))
        if self.on_stats:
            self.on_stats(self.auto)
        return Gst.FlowReturn.OK

    def start(self):
        self.pipeline.set_state(Gst.State.PLAYING)

    def stop(self):
        self.pipeline.set_state(Gst.State.NULL)
        self.auto.close()
        if hasattr(self, "lens"):
            os.close(self.lens)
            del self.lens

    def frame(self):
        return self.frames.emit("try-pull-sample", 2 * Gst.SECOND)

    def grey(self, step=3):
        """Every `step`-th line of the middle of a fresh frame."""
        sample = self.frame()
        if sample is None:
            raise RuntimeError("камера не отдаёт кадры")
        shape = sample.get_caps().get_structure(0)
        width, height = shape.get_value("width"), shape.get_value("height")
        data = sample.get_buffer().extract_dup(0, width * height)
        left, span = width * 3 // 8, width // 4
        return [data[y * width + left:y * width + left + span]
                for y in range(height * 3 // 8, height * 5 // 8, step)]

    def sharpness(self):
        total = 0
        for line in self.grey():
            total += sum((a - b) * (a - b) for a, b in zip(line[2::2], line[::2]))
        return total

    def focus(self):
        """Look for the sharpest picture: a coarse pass over the whole range, then a fine one."""
        lens = next((node for name, node in subdevices().items() if name.startswith("dw97")), None)
        if lens is None:
            return None
        if not hasattr(self, "lens"):
            self.lens = os.open(lens, os.O_RDWR | os.O_CLOEXEC)

        def look(position):
            fcntl.ioctl(self.lens, VIDIOC_S_CTRL, struct.pack("Ii", CID_FOCUS, position))
            for _ in range(2):  # frames taken while the lens was still moving
                self.frame()
            return self.sharpness(), position

        best = max(look(p) for p in range(0, 1024, 128))
        for reach in (64, 24):
            best = max(best, *(look(p) for p in (best[1] - reach, best[1] + reach) if 0 <= p < 1024))
        look(best[1])
        return best[1]

    def save(self, path, turn=0):
        """Write the next frame as a JPEG, turned the way the tablet is held."""
        sample = self.frame()
        if sample is None:
            raise RuntimeError("камера не отдаёт кадры")
        method = {0: "none", 90: "clockwise", 180: "rotate-180", 270: "counterclockwise"}[turn]
        pipeline = Gst.parse_launch(
            f"appsrc name=in ! videoconvert ! videoflip method={method} ! jpegenc quality=92 ! filesink name=out")
        pipeline.get_by_name("out").set_property("location", path)
        source = pipeline.get_by_name("in")
        source.set_property("caps", sample.get_caps())
        source.set_property("format", Gst.Format.TIME)
        pipeline.set_state(Gst.State.PLAYING)
        picture = Gst.Buffer.new_wrapped(sample.get_buffer().extract_dup(0, sample.get_buffer().get_size()))
        picture.pts, picture.duration = 0, Gst.SECOND // 30
        source.emit("push-buffer", picture)
        source.emit("end-of-stream")
        message = pipeline.get_bus().timed_pop_filtered(
            10 * Gst.SECOND, Gst.MessageType.EOS | Gst.MessageType.ERROR)
        pipeline.set_state(Gst.State.NULL)
        if message is None or message.type == Gst.MessageType.ERROR:
            raise RuntimeError("снимок не записался")
