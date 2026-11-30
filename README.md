# Video Receiver

This receiver supports H.264 video over SRT or plain UDP using OpenCV and
FFmpeg.

## Receive SRT

Listen for SRT connections on ports 5000-5007:

```powershell
python -m video_receiver.udp_video_receiver
```

Listen on only one port with a 200 ms SRT latency buffer:

```powershell
python -m video_receiver.udp_video_receiver --port 5000
```

For an SRT caller connection, use the sender hostname and select caller mode:

```powershell
python -m video_receiver.udp_video_receiver --host 172.30.21.1 --port 5000 --srt-mode caller
```

The SRT latency can be adjusted in milliseconds:

```powershell
python -m video_receiver.udp_video_receiver --port 5000 --srt-latency 250
```

## Receive UDP

To retain the previous UDP behavior:

```powershell
python -m video_receiver.udp_video_receiver --protocol udp --host 172.30.21.1 --port 5000
```