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
# 1x and largest useful gain, lines of a full frame, extra lines allowed in the dark, black level.
# "size" is the largest picture that still shows the whole field of view: bigger ones are cut out of the middle
SENSORS = {
    "ov5693": dict(input=0, unity=16, gain=127, lines=2070, blank=134, extra=2000, black=1536,
                   size=(1280, 960)),
    "t4ka3": dict(input=1, unity=128, gain=1500, lines=2486, blank=32, extra=2400, black=4096,
                  size=(1600, 1200)),
}
STAT_W, STAT_H = 64, 48


class Look:
    """What the person at the camera chose. 0 is the default everywhere, -1 and 1 are the ends."""
    brightness = contrast = saturation = warmth = sharpness = 0.0
    mirror = False


# The ISP fills the whole 0-255 range but does not say so. Taken for the usual 16-235, blacks turn
# grey in a JPEG and shadows vanish on the screen
FULL_RANGE = 'capssetter caps="video/x-raw,colorimetry=(string)1:4:0:0"'


def balance(look, dark):
    """videobalance settings. The ISP gives a flat picture: it has no colour matrix and no black point
    set, so the colours are strengthened and the darkest part of the picture is brought down to black."""
    stretch = min(1.3, 255 / (255 - dark))
    slope = 1.08 * (1 + 0.3 * look.contrast)  # around the middle tones
    contrast = min(2.0, stretch * slope)
    shift = 110 * (1 - slope) - dark * contrast
    # videobalance itself turns around 16
    return dict(contrast=contrast, brightness=(shift + 16 * (contrast - 1)) / 255,
                saturation=min(2.0, max(0.0, 1.7 * (1 + 0.6 * look.saturation))))


def limited(values):
    """The same settings for a video: players expect 16-235 there."""
    scale = 219 / 255
    return dict(contrast=values["contrast"] * scale, brightness=scale * (16 / 255 + values["brightness"]),
                saturation=values["saturation"] * 224 / 255)


def cut(zoom, width, height):
    """videocrop settings that keep the middle of the picture. Both sides shrink in the same even steps,
    so that it stays exactly 4:3."""
    step = 2 * round(width * (1 - 1 / zoom) / 16)
    across, down = step * 4, step * 4 * height // width
    return dict(left=across, right=across, top=down, bottom=down)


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
        self.look = Look()
        self.dark = 0.0
        self.isp = None
        self.hold = False  # keeps the exposure while the sharpness is compared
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
        red, blue = (min(7.9, gain * tint) for gain, tint in zip((self.red, self.blue), self.tint()))
        try:
            fcntl.ioctl(self.isp, S_BLACK_LEVEL, struct.pack("5I2H", 1, black, black, black, black, 0, 63))
            fcntl.ioctl(self.isp, S_WHITE_BALANCE,
                        struct.pack("5I", 3, one, int(red * one), int(blue * one), one))
        except OSError as error:
            print("ISP colour settings:", error)
            self.isp = None

    def tint(self):
        return 1 + 0.25 * self.look.warmth, 1 - 0.25 * self.look.warmth

    def measure(self, rgb):
        """Adjust to a small RGB picture."""
        reds, greens, blues = rgb[0::3], rgb[1::3], rgb[2::3]
        count = len(greens)
        lumas = [(3 * r + 6 * g + b) // 10 for r, g, b in zip(reds, greens, blues)]
        mean = sum(lumas) / count
        burnt = sum(1 for v in lumas if v > 245) / count
        target = (105 if burnt < 0.04 else 85) * 1.7 ** self.look.brightness
        dark = min(50, sorted(lumas)[count // 50]) * 0.8
        self.dark += (dark - self.dark) * 0.3  # slowly, or the preview flickers
        ratio = target / max(mean, 4)
        if abs(ratio - 1) > 0.08 and not self.hold:
            self.level *= max(0.4, min(2.5, ratio ** 1.6)) ** 0.7
            top = (self.spec["lines"] + self.spec["extra"]) * self.spec["gain"] / self.spec["unity"]
            self.level = max(8.0, min(top, self.level))
            self.apply_exposure()
        # Grey world over the parts that are neither dark nor burnt out
        used = [(r, g, b) for r, g, b in zip(reds, greens, blues) if 25 < g < 235 and r < 245 and b < 245]
        if len(used) > count // 20:
            r, g, b = (sum(p[i] for p in used) / len(used) for i in range(3))
            r, b = (value / tint for value, tint in zip((r, b), self.tint()))  # or it would undo the choice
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

    def __init__(self, sensor, sink, width=None, height=None, on_stats=None):
        Gst.init(None)
        width, height = width or SENSORS[sensor]["size"][0], height or SENSORS[sensor]["size"][1]
        nodes = subdevices()
        self.sensor, self.size = sensor, (width, height)
        self.on_stats = on_stats
        self.auto = Automatics(sensor, nodes[sensor])
        node = video_node()
        # The input stays selected after closing, and GStreamer cannot pick it by itself
        fd = open_node(node)
        fcntl.ioctl(fd, VIDIOC_S_INPUT, struct.pack("i", SENSORS[sensor]["input"]))
        os.close(fd)
        self.pipeline = Gst.parse_launch(
            f"v4l2src name=src device={node} ! video/x-raw,format=NV12,width={width},height={height} ! {FULL_RANGE} ! tee name=t "
            f"t. ! queue max-size-buffers=1 leaky=downstream ! {sink} "
            f"t. ! queue name=few max-size-buffers=1 leaky=downstream "
            f"! videoscale method=nearest-neighbour ! video/x-raw,width={STAT_W},height={STAT_H} ! videoconvert "
            f"! video/x-raw,format=RGB ! appsink name=stats emit-signals=true max-buffers=1 drop=true sync=false "
            f"t. ! queue max-size-buffers=1 leaky=downstream ! appsink name=frames max-buffers=1 drop=true sync=false")
        self.source = self.pipeline.get_by_name("src")
        self.frames = self.pipeline.get_by_name("frames")
        self.tap = None  # gets a copy of every full frame while a video is recorded
        self.source.get_static_pad("src").add_probe(Gst.PadProbeType.BUFFER, self._tap)
        self.spot = 0.5, 0.5
        self.count = 0
        self.pipeline.get_by_name("few").get_static_pad("sink").add_probe(Gst.PadProbeType.BUFFER, self._thin_out)
        self.pipeline.get_by_name("stats").connect("new-sample", self._stats)

    def _thin_out(self, _pad, _info):
        self.count += 1
        return Gst.PadProbeReturn.OK if self.count % 5 == 0 else Gst.PadProbeReturn.DROP

    def _tap(self, pad, info):
        tap = self.tap
        if tap:  # a copy, because the driver has only a few buffers and wants them back
            tap(info.get_buffer().copy_deep(), pad.get_current_caps())
        return Gst.PadProbeReturn.OK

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

    def grey(self, sample=None, step=3):
        """Every `step`-th line of a fresh frame around the spot to focus on."""
        sample = sample or self.frame()
        if sample is None:
            raise RuntimeError("камера не отдаёт кадры")
        shape = sample.get_caps().get_structure(0)
        width, height = shape.get_value("width"), shape.get_value("height")
        data = sample.get_buffer().extract_dup(0, width * height)
        span, rows = width // 4, height // 4
        left = int(max(0, min(width - span, self.spot[0] * width - span / 2)))
        top = int(max(0, min(height - rows, self.spot[1] * height - rows / 2)))
        return [data[y * width + left:y * width + left + span]
                for y in range(top, top + rows, step)]

    def sharpness(self, sample=None):
        total = 0
        for line in self.grey(sample):
            total += sum((a - b) * (a - b) for a, b in zip(line[2::2], line[::2]))
        return total

    def focus(self, spot=(0.5, 0.5)):
        """`spot` is a place in the unturned picture, 0 to 1 each way. Look for the sharpest picture: a coarse pass over the whole range, then a fine one."""
        lens = next((node for name, node in subdevices().items() if name.startswith("dw97")), None)
        if lens is None:
            return None
        if not hasattr(self, "lens"):
            try:
                self.lens = os.open(lens, os.O_RDWR | os.O_CLOEXEC)
            except OSError as error:
                print("Focus motor:", error)
                return None

        self.spot = spot
        self.auto.hold = True
        try:
            return self._search()
        finally:
            self.auto.hold = False

    def now(self):
        return self.pipeline.get_clock().get_time() - self.pipeline.get_base_time()

    def _search(self):
        def look(position):
            fcntl.ioctl(self.lens, VIDIOC_S_CTRL, struct.pack("Ii", CID_FOCUS, position))
            # The lens takes 0.13 s to come to rest. Counting frames is not enough: on a busy tablet
            # they come late, and the sharpness would be put down to the wrong position
            rest = self.now() + 140 * Gst.MSECOND
            for _ in range(20):
                sample = self.frame()
                if sample is None or sample.get_buffer().pts >= rest:
                    break
            return self.sharpness(sample), position

        best = max(look(p) for p in range(0, 1024, 128))
        for reach in (64, 24):
            best = max(best, *(look(p) for p in (best[1] - reach, best[1] + reach) if 0 <= p < 1024))
        look(best[1])
        return best[1]

    def save(self, path, turn=0, mirror=False, zoom=1.0):
        """Write the next frame as a JPEG, turned the way the tablet is held."""
        crop = " ".join(f"{name}={value}" for name, value in cut(zoom, *self.size).items())
        sample = self.frame()
        if sample is None:
            raise RuntimeError("камера не отдаёт кадры")
        method = ({0: "horizontal-flip", 90: "upper-left-diagonal", 180: "vertical-flip", 270: "upper-right-diagonal"}
                  if mirror else {0: "none", 90: "clockwise", 180: "rotate-180", 270: "counterclockwise"})[turn]
        look = self.auto.look
        colour = " ".join(f"{name}={value:.3f}" for name, value in balance(look, self.auto.dark).items())
        sharp = 0.8 + 0.8 * look.sharpness  # a negative blur sharpens
        sharpen = f"! gaussianblur sigma=-{sharp:.2f} ! videoconvert " if sharp > 0.1 else ""
        pipeline = Gst.parse_launch(
            f"appsrc name=in ! videocrop {crop} ! videobalance {colour} ! videoconvert {sharpen}! videoflip method={method} ! videoconvert ! video/x-raw,format=RGB ! jpegenc quality=92 ! filesink name=out")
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


def h264_encoder(kilobits):
    """The chip encodes H.264 itself, but the free build of the driver lacks the programs for it and
    crashes; i965-va-driver-shaders has them. Without that package the processor does the work."""
    if os.path.exists("/usr/share/doc/i965-va-driver-shaders") and Gst.ElementFactory.find("vah264enc"):
        # Straight into the encoder a frame now and then loses its first 128 KB: a black band on top
        return f"vapostproc ! video/x-raw(memory:VAMemory),format=NV12 ! vah264enc bitrate={kilobits} key-int-max=60"
    return f"videoconvert ! openh264enc bitrate={kilobits * 1000} complexity=low gop-size=60"


class Recorder:
    """A video file fed with frames from a Camera. The camera may be changed on the way."""

    def __init__(self, path, size, sound, turn, colours):
        Gst.init(None)
        self.path, self.turn = path, turn
        width, height = size
        tag = {0: "rotate-0", 90: "rotate-90", 180: "rotate-180", 270: "rotate-270"}[turn]
        # Written in pieces first, so that a sudden loss of power leaves a file that still plays
        self.pipeline = Gst.parse_launch(
            "appsrc name=in is-live=true format=time max-buffers=6 leaky-type=downstream "
            "! videocrop name=crop ! videobalance name=tone ! videoflip name=flip ! queue max-size-buffers=3 "
            f"! videoscale ! video/x-raw,width={width},height={height},pixel-aspect-ratio=1/1 "
            # vah264enc counts frames instead of reading their times, so they have to come evenly
            "! videorate ! video/x-raw,framerate=30/1 "
            '! capssetter caps="video/x-raw,colorimetry=(string)bt601" '
            f"! {h264_encoder(5 * width * height // 1000)} ! h264parse "
            f'! taginject scope=stream tags="image-orientation={tag}" ! queue ! mux. '
            + ("pulsesrc name=sound ! queue ! audioconvert ! audioresample ! audio/x-raw,rate=48000,channels=2 "
               "! avenc_aac bitrate=128000 ! queue ! mux. " if sound else "")
            + "mp4mux name=mux fragment-duration=1000 fragment-mode=first-moov-then-finalise ! filesink name=out")
        self.pipeline.get_by_name("out").set_property("location", path)
        self.feed = self.pipeline.get_by_name("in")
        self.tone = self.pipeline.get_by_name("tone")
        self.flip = self.pipeline.get_by_name("flip")
        self.colour(colours)
        self.frames, self.paused = 0, False
        self.pipeline.set_state(Gst.State.PLAYING)

    def pause(self, on):
        """The time of the pipeline stands still meanwhile, so the file has no gap."""
        self.paused = on
        self.pipeline.set_state(Gst.State.PAUSED if on else Gst.State.PLAYING)

    def zoom(self, margins):
        for name, value in margins.items():
            self.pipeline.get_by_name("crop").set_property(name, value)

    def colour(self, values):
        for name, value in limited(values).items():
            if abs(self.tone.get_property(name) - value) > 0.01:
                self.tone.set_property(name, value)

    def aim(self, turn):
        """The file has one direction for all of it, and the two cameras lie opposite ways in portrait."""
        self.flip.set_property("video-direction", 2 if (turn - self.turn) % 360 == 180 else 0)

    def push(self, frame, caps):
        clock = self.pipeline.get_clock()
        if not clock or self.paused:  # no clock: still starting
            return
        frame.pts = frame.dts = max(0, clock.get_time() - self.pipeline.get_base_time())
        frame.duration = Gst.CLOCK_TIME_NONE
        self.frames += 1
        self.feed.emit("push-sample", Gst.Sample.new(frame, caps, None, None))

    def error(self):
        message = self.pipeline.get_bus().pop_filtered(Gst.MessageType.ERROR)
        return message.parse_error()[0].message if message else None

    def finish(self):
        """Close the file; takes up to a few seconds."""
        if self.paused:
            self.pause(False)
        self.feed.emit("end-of-stream")
        sound = self.pipeline.get_by_name("sound")
        if sound:
            sound.send_event(Gst.Event.new_eos())
        message = self.pipeline.get_bus().timed_pop_filtered(
            10 * Gst.SECOND, Gst.MessageType.EOS | Gst.MessageType.ERROR)
        self.pipeline.set_state(Gst.State.NULL)
        if message is None:
            raise RuntimeError("видео не дописалось")
        if message.type == Gst.MessageType.ERROR:
            raise RuntimeError(message.parse_error()[0].message)
