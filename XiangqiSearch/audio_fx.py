"""生成短促木质落子声和将军提示音，无需外部音频文件。"""
from io import BytesIO
from math import pi, sin
from array import array
import wave


def audio(kind):
    rate = 22050
    capture = kind & 1
    notes = [(f, 0, .23 if capture else .11) for f in
             ((235, 515, 970) if capture else (440, 845))]
    if capture:
        notes.append((165, .055, .31))
    if kind & 2:
        notes.extend([(659, .12, .38), (988, .24, .56)])
    samples = array('h', [0])*int(rate*.84)
    for freq, delay, duration in notes:
        for i in range(int(rate*duration)):
            t = i/rate
            samples[int(delay*rate)+i] += int(4259*(.0001/.13)**(t/duration)*sin(2*pi*freq*t))
    data = BytesIO()
    with wave.open(data, 'wb') as stream:
        stream.setparams((1, 2, rate, 0, 'NONE', ''))
        stream.writeframes(samples.tobytes())
    return data.getvalue()
