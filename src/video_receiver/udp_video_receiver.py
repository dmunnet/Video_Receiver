"""Display a video stream sent over SRT or UDP (for example, H.264 in MPEG-TS).

Install with: python -m pip install opencv-python
"""

import argparse
import queue
import sys
import threading
import time

import cv2
import numpy as np

DEFAULT_PORTS = (5000,5001,5002,5003,5004,5005,5006,5007)
READ_TIMEOUT_MILLISECONDS = 1000
STREAM_IDLE_TIMEOUT_SECONDS = 3
DEFAULT_PROTOCOL = "srt"
DEFAULT_SRT_MODE = "listener"
DEFAULT_SRT_LATENCY_MILLISECONDS = 200


class VideoStream:
    def __init__(
        self,
        host: str,
        port: int,
        protocol: str = DEFAULT_PROTOCOL,
        srt_mode: str = DEFAULT_SRT_MODE,
        srt_latency_milliseconds: int = DEFAULT_SRT_LATENCY_MILLISECONDS,
    ) -> None:
        self.port = port
        self.protocol = protocol
        self.window_name = f"{protocol.upper()} {port}"

        if protocol == "udp":
            stream_url = (
                f"udp://{host}:{port}?fifo_size=5000000&overrun_nonfatal=1"
            )
        else:
            srt_host = host if srt_mode == "caller" else "0.0.0.0"
            latency_microseconds = srt_latency_milliseconds * 1000
            stream_url = (
                f"srt://{srt_host}:{port}"
                f"?mode={srt_mode}&latency={latency_microseconds}"
            )

        self.stream_url = stream_url
        self.capture = cv2.VideoCapture(
            stream_url,
            cv2.CAP_FFMPEG,
            [cv2.CAP_PROP_READ_TIMEOUT_MSEC, READ_TIMEOUT_MILLISECONDS],
        )
        self.frames: queue.Queue[tuple[float, np.ndarray]] = queue.Queue(maxsize=1)
        self.stop_event = threading.Event()
        self.reader: threading.Thread | None = None
        self.last_frame_at: float | None = None
        self.window_open = False

    def start(self) -> None:
        self.reader = threading.Thread(target=self._read_frames, daemon=True)
        self.reader.start()

    def _read_frames(self) -> None:
        while not self.stop_event.is_set():
            received, frame = self.capture.read()
            if not received:
                time.sleep(0.01)
                continue

            item = (time.monotonic(), frame)
            try:
                self.frames.put_nowait(item)
            except queue.Full:
                try:
                    self.frames.get_nowait()
                except queue.Empty:
                    pass
                self.frames.put_nowait(item)

    def stop(self) -> None:
        self.stop_event.set()
        if self.reader is not None:
            self.reader.join(READ_TIMEOUT_MILLISECONDS / 1000 + 1)
        self.capture.release()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--host",
        default="",
        help="Sender host for caller mode (default: listen on all interfaces)",
    )
    parser.add_argument(
        "--port",
        type=int,
        action="append",
        help="Port to listen on or connect to; may be repeated "
        "(default: 5000, 5001, 5002, 5003, 5004, 5005, 5006, 5007)",
    )
    parser.add_argument(
        "--protocol",
        choices=("srt", "udp"),
        default=DEFAULT_PROTOCOL,
        help="Input protocol (default: srt)",
    )
    parser.add_argument(
        "--srt-mode",
        choices=("listener", "caller"),
        default=DEFAULT_SRT_MODE,
        help="SRT connection mode (default: listener)",
    )
    parser.add_argument(
        "--srt-latency",
        type=int,
        default=DEFAULT_SRT_LATENCY_MILLISECONDS,
        help="SRT latency buffer in milliseconds (default: 200)",
    )
    args = parser.parse_args()

    ports = args.port or DEFAULT_PORTS
    streams = [
        VideoStream(
            args.host,
            port,
            args.protocol,
            args.srt_mode,
            args.srt_latency,
        )
        for port in ports
    ]

    open_streams = streams
    for stream in streams:
        if stream.protocol == "udp" and not stream.capture.isOpened():
            print(
                f"Could not open {args.protocol.upper()} port {stream.port}. "
                "Check that OpenCV has FFmpeg support and that the port is "
                "available.",
                file=sys.stderr,
            )
            stream.capture.release()
            open_streams = [item for item in open_streams if item is not stream]

    if not open_streams:
        return 1

    for stream in open_streams:
        stream.start()
    print(
        f"Listening for video on {args.protocol.upper()} ports "
        f"{', '.join(str(stream.port) for stream in open_streams)}. "
        "Press q or Esc to quit."
    )

    has_received_stream = False
    try:
        while True:
            now = time.monotonic()
            for stream in open_streams:
                try:
                    frame_at, frame = stream.frames.get_nowait()
                except queue.Empty:
                    pass
                else:
                    stream.last_frame_at = frame_at
                    has_received_stream = True
                    if not stream.window_open:
                        print(
                            f"Video stream detected on "
                            f"{stream.protocol.upper()} port {stream.port}."
                        )
                        stream.window_open = True
                    cv2.imshow(stream.window_name, frame)

                if (
                    stream.window_open
                    and stream.last_frame_at is not None
                    and now - stream.last_frame_at >= STREAM_IDLE_TIMEOUT_SECONDS
                ):
                    print(
                        f"Video stream stopped on "
                        f"{stream.protocol.upper()} port {stream.port}."
                    )
                    cv2.destroyWindow(stream.window_name)
                    stream.window_open = False
                    stream.last_frame_at = None

            if has_received_stream and not any(
                stream.window_open for stream in open_streams
            ):
                return 0

            key = cv2.waitKey(1) & 0xFF
            if key == ord("q") or key == 27:
                return 0
    finally:
        for stream in open_streams:
            stream.stop()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    raise SystemExit(main())
