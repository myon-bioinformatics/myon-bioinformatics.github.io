"""Scientific sampled-signal processing: PCM WAV / AIFF, levels, fft/ifft, magnitude_spectrum,
stft, dominant_frequency, fundamental_frequency (pitch), resample (transposition), note names ⇄ MIDI ⇄ Hz,
note_plan (typed notes, rests, degrees and chords as a timed, pitched score), lowpass, highpass, bandpass and
silence detection.

Transferred from SakAnalytics a7ed28d5b632de62377c6b9a951ca1c80b79bcf1 (MIT). Channel × frame;
standard library only. Numerical sampling of sinusoids stays in ssislib.wave.
"""
from __future__ import annotations

import math
from itertools import islice


_MAX_IFFT_LENGTH = 1_048_576


def _pcm_scale(sampwidth):
    return 1 << (8 * sampwidth - 1)


def _require_samples(samples):
    """Return ``(channels, nframes)``. Each channel is a list of finite floats."""
    if isinstance(samples, (str, bytes)) or not hasattr(samples, "__iter__"):
        raise ValueError("samples must be a nonempty sequence of channels")
    channels = []
    nframes = None
    for channel in samples:
        if isinstance(channel, (str, bytes)) or not hasattr(channel, "__iter__"):
            raise ValueError("each channel must be a sequence of finite numbers")
        frames = []
        for value in channel:
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError("sample values must be finite numbers")
            frames.append(float(value))
        if nframes is None:
            nframes = len(frames)
        elif len(frames) != nframes:
            raise ValueError("all channels must have the same number of frames")
        channels.append(frames)
    if not channels:
        raise ValueError("samples must contain at least one channel")
    return channels, nframes


def _quantize(value, sampwidth):
    scale = _pcm_scale(sampwidth)
    integer = round(value * scale)
    if integer == scale:
        integer = scale - 1
    return integer


def _pack_frames(channels, sampwidth):
    import struct
    nchannels = len(channels)
    nframes = len(channels[0])
    raw = bytearray(nframes * nchannels * sampwidth)
    offset = 0
    for index in range(nframes):
        for channel in channels:
            integer = _quantize(channel[index], sampwidth)
            if sampwidth == 1:
                raw[offset] = integer + 128
                offset += 1
            elif sampwidth == 2:
                struct.pack_into("<h", raw, offset, integer)
                offset += 2
            elif sampwidth == 3:
                unsigned = integer & 0xFFFFFF
                raw[offset] = unsigned & 0xFF
                raw[offset + 1] = (unsigned >> 8) & 0xFF
                raw[offset + 2] = (unsigned >> 16) & 0xFF
                offset += 3
            else:
                struct.pack_into("<i", raw, offset, integer)
                offset += 4
    return bytes(raw)


def _unpack_frames(raw, nchannels, sampwidth):
    import struct
    scale = _pcm_scale(sampwidth)
    nframes = len(raw) // (nchannels * sampwidth)
    samples = [[] for _ in range(nchannels)]
    offset = 0
    for _ in range(nframes):
        for channel in range(nchannels):
            if sampwidth == 1:
                integer = raw[offset] - 128
                offset += 1
            elif sampwidth == 2:
                integer = struct.unpack_from("<h", raw, offset)[0]
                offset += 2
            elif sampwidth == 3:
                unsigned = raw[offset] | (raw[offset + 1] << 8) | (raw[offset + 2] << 16)
                integer = unsigned - 0x1000000 if unsigned >= 0x800000 else unsigned
                offset += 3
            else:
                integer = struct.unpack_from("<i", raw, offset)[0]
                offset += 4
            samples[channel].append(integer / scale)
    return samples



_WAVE_FORMAT_PCM = 1
_WAVE_FORMAT_EXTENSIBLE = 0xFFFE
_KSDATAFORMAT_SUBTYPE_PCM = bytes.fromhex("0100000000001000800000aa00389b71")
_PCM_BITS = (8, 16, 24, 32)


def _available_bytes(handle):
    """Remaining bytes in ``handle``, or ``None`` if the length is unknown."""
    import os
    try:
        here = handle.tell()
        handle.seek(0, os.SEEK_END)
        end = handle.tell()
        handle.seek(here, os.SEEK_SET)
    except OSError:
        return None
    return max(0, end - here)


def _read_stepped(handle, count):
    """Read ``count`` bytes in small steps. Does not request ``count`` up front."""
    chunks = []
    left = count
    while left:
        piece = handle.read(min(left, 65536))
        if not piece:
            raise ValueError("unsupported or invalid WAV: unexpected end of file")
        chunks.append(piece)
        left -= len(piece)
    if len(chunks) == 1:
        return chunks[0]
    return b"".join(chunks)


def _skip_stepped(handle, count):
    left = count
    while left:
        piece = handle.read(min(left, 65536))
        if not piece:
            raise ValueError("unsupported or invalid WAV: unexpected end of file")
        left -= len(piece)


def _parse_pcm_wav(handle):
    """Parse uncompressed integer PCM from an open binary handle."""
    import os
    import struct

    def read_exact(count):
        data = handle.read(count)
        if len(data) != count:
            raise ValueError("unsupported or invalid WAV: unexpected end of file")
        return data
    if read_exact(4) != b"RIFF":
        raise ValueError("unsupported or invalid WAV: file does not start with RIFF id")
    riff_size = struct.unpack("<I", read_exact(4))[0]
    if riff_size < 4:
        raise ValueError("unsupported or invalid WAV: not a WAVE file")
    if read_exact(4) != b"WAVE":
        raise ValueError("unsupported or invalid WAV: not a WAVE file")
    remaining = riff_size - 4
    known = _available_bytes(handle)
    seekable = known is not None
    if seekable:
        remaining = min(remaining, known)

    def read_limited(count):
        nonlocal remaining
        if count > remaining:
            raise ValueError("unsupported or invalid WAV: unexpected end of file")
        if seekable:
            data = handle.read(count) if count else b""
            if len(data) != count:
                raise ValueError("unsupported or invalid WAV: unexpected end of file")
        else:
            data = _read_stepped(handle, count)
        remaining -= count
        return data

    def skip_limited(count):
        nonlocal remaining
        if count > remaining:
            raise ValueError("unsupported or invalid WAV: unexpected end of file")
        if count:
            if seekable:
                handle.seek(count, os.SEEK_CUR)
            else:
                _skip_stepped(handle, count)
        remaining -= count

    fmt_payload = None
    raw = None
    while remaining >= 8:
        name, size = struct.unpack("<4sI", read_limited(8))
        if name == b"fmt " and fmt_payload is None:
            fmt_payload = read_limited(size)
        elif name == b"data" and raw is None:
            raw = read_limited(size)
        else:
            skip_limited(size)
        # wave (and some writers) omit the pad on a final odd-sized chunk.
        if size % 2 and remaining >= 1:
            skip_limited(1)
        if fmt_payload is not None and raw is not None:
            break
    if fmt_payload is None or len(fmt_payload) < 16:
        raise ValueError("unsupported or invalid WAV: fmt chunk missing or too short")
    if raw is None:
        raise ValueError("unsupported or invalid WAV: data chunk missing")
    format_tag, nchannels, rate, _avg, _align, bits = struct.unpack_from("<HHIIHH", fmt_payload, 0)
    if format_tag == _WAVE_FORMAT_EXTENSIBLE and len(fmt_payload) >= 40:
        if fmt_payload[24:40] != _KSDATAFORMAT_SUBTYPE_PCM:
            raise ValueError("only uncompressed PCM WAV is supported")
        valid_bits = struct.unpack_from("<H", fmt_payload, 18)[0]
        if valid_bits != 0 and valid_bits != bits:
            raise ValueError("wValidBitsPerSample must be 0 or equal to the container width")
    elif format_tag != _WAVE_FORMAT_PCM:
        raise ValueError("only uncompressed PCM WAV is supported")
    if bits not in _PCM_BITS:
        raise ValueError("PCM bit depth must be 8, 16, 24 or 32, got " + repr(bits))
    if nchannels < 1:
        raise ValueError("WAV must have at least one channel")
    if rate < 1:
        raise ValueError("rate must be a positive integer")
    sampwidth = bits // 8
    frame_size = sampwidth * nchannels
    if len(raw) % frame_size:
        raise ValueError("WAV frame data length does not match header")
    samples = _unpack_frames(raw, nchannels, sampwidth)
    return {"rate": rate, "sampwidth": sampwidth, "channels": nchannels, "samples": samples}


def _read_pcm_wav(path):
    """Read uncompressed integer PCM (including EXTENSIBLE PCM) without wave."""
    import os
    with open(os.fspath(path), "rb") as handle:
        return _parse_pcm_wav(handle)



def read_wav(path):
    """Read a PCM WAV file as ``{rate, sampwidth, channels, samples}``.

    ``samples`` is channel × frame, with values in ``[-1, 1]``. Only
    uncompressed integer PCM of 8, 16, 24 or 32 bits is accepted (8-bit
    unsigned, others signed little-endian), including WAVE_FORMAT_EXTENSIBLE
    whose subtype is integer PCM. ``wBitsPerSample`` must be 8, 16, 24 or 32.
    For EXTENSIBLE, ``wValidBitsPerSample`` must be 0 or equal to that width.
    Any other encoding or bit depth raises ValueError.
    """
    return _read_pcm_wav(path)


def read_aiff(path):
    """Read an AIFF or AIFF-C file as :func:`read_wav` does: ``{rate, sampwidth, channels, samples}``.

    Only uncompressed integer PCM of 8, 16, 24 or 32 bits is accepted: AIFF (big-endian), and AIFF-C whose
    compression type is ``NONE`` / ``twos`` (big-endian) or ``sowt`` (little-endian). ``samples`` is
    channel × frame in ``[-1, 1]``. Anything else, or a truncated file, raises ValueError.
    """
    import os
    import struct
    with open(os.fspath(path), "rb") as handle:
        head = handle.read(12)
        if len(head) != 12 or head[:4] != b"FORM" or head[8:] not in (b"AIFF", b"AIFC"):
            raise ValueError("unsupported or invalid AIFF: not a FORM AIFF/AIFC file")
        common = sound = None
        while (chunk := handle.read(8)):
            if len(chunk) != 8:
                raise ValueError("unsupported or invalid AIFF: unexpected end of file")
            size = struct.unpack(">L", chunk[4:])[0]
            if size > (_available_bytes(handle) or 0):
                raise ValueError("unsupported or invalid AIFF: unexpected end of file")
            if chunk[:4] == b"COMM" and common is None:
                common = _read_stepped(handle, size)
            elif chunk[:4] == b"SSND" and sound is None:
                sound = _read_stepped(handle, size)
            else:
                _skip_stepped(handle, size)
            if size % 2:
                handle.read(1)
    if common is None or sound is None or len(common) < 18 or len(sound) < 8:
        raise ValueError("unsupported or invalid AIFF: COMM and SSND are required")
    channels, nframes, bits = struct.unpack(">hLh", common[:8])
    kind = common[18:22] if head[8:] == b"AIFC" else b"NONE"
    if kind not in (b"NONE", b"twos", b"sowt") or bits not in _PCM_BITS or channels < 1:
        raise ValueError("unsupported or invalid AIFF: only uncompressed 8/16/24/32-bit integer PCM")
    exponent, mantissa = struct.unpack(">HQ", common[8:18])      # the rate: an 80-bit extended float
    rate = math.ldexp(mantissa, (exponent & 0x7FFF) - 16383 - 63) if mantissa else 0.0
    if exponent & 0x8000 or not math.isfinite(rate) or rate <= 0 or rate != int(rate):
        raise ValueError("unsupported or invalid AIFF: sample rate must be a positive integer")
    width = bits // 8
    offset = struct.unpack(">L", sound[:4])[0]
    raw = sound[8 + offset:8 + offset + nframes * channels * width]
    if len(raw) != nframes * channels * width:
        raise ValueError("unsupported or invalid AIFF: unexpected end of file")
    if width == 1:                                               # AIFF's 8-bit is signed, WAV's unsigned
        raw = bytes(value ^ 0x80 for value in raw)
    elif kind != b"sowt":                                        # big-endian → the little-endian frames WAV holds
        raw = b"".join(raw[index:index + width][::-1] for index in range(0, len(raw), width))
    return {"rate": int(rate), "sampwidth": width, "channels": channels, "samples": _unpack_frames(raw, channels, width)}


def read_audio(path):
    """Read a PCM recording by what the file is (``FORM`` → :func:`read_aiff`, otherwise :func:`read_wav`)."""
    import os
    with open(os.fspath(path), "rb") as handle:
        form = handle.read(4) == b"FORM"
    return read_aiff(path) if form else read_wav(path)


def write_wav(path, samples, *, rate, sampwidth=2):
    """Write ``samples`` (channel × frame, values in ``[-1, 1]``) as PCM WAV.

    ``sampwidth`` is the byte width (1, 2, 3 or 4). Values outside ``[-1, 1]``,
    a non-finite value, or channels of unequal length raise ValueError.
    ``1.0`` is stored as the maximum positive PCM value for that width.
    """
    import os
    import wave
    if isinstance(sampwidth, bool) or not isinstance(sampwidth, int) or sampwidth not in (1, 2, 3, 4):
        raise ValueError("sampwidth must be 1, 2, 3 or 4")
    if isinstance(rate, bool) or not isinstance(rate, int) or rate < 1:
        raise ValueError("rate must be a positive integer")
    channels, _nframes = _require_samples(samples)
    for channel in channels:
        for value in channel:
            if value < -1.0 or value > 1.0:
                raise ValueError("sample values must be finite and inside [-1, 1]")
    raw = _pack_frames(channels, sampwidth)
    with wave.open(os.fspath(path), "wb") as handle:
        handle.setnchannels(len(channels))
        handle.setsampwidth(sampwidth)
        handle.setframerate(rate)
        handle.writeframes(raw)


def mix_mono(samples):
    """Average every channel into one. The result is ``[[frame, ...]]``."""
    channels, nframes = _require_samples(samples)
    if len(channels) == 1:
        return [channels[0][:]]
    count = len(channels)
    return [[sum(channel[index] for channel in channels) / count for index in range(nframes)]]


def normalize(samples, *, peak=1.0):
    """Scale so the peak amplitude becomes ``peak``. Silence is returned unchanged."""
    if isinstance(peak, bool) or not isinstance(peak, (int, float)) or not math.isfinite(peak) or peak <= 0:
        raise ValueError("peak must be a finite number greater than 0")
    channels, _nframes = _require_samples(samples)
    current = peak_amplitude(channels)
    if current == 0:
        return [channel[:] for channel in channels]
    gain = peak / current
    return [[value * gain for value in channel] for channel in channels]


def _peak_amplitude(channels, nframes):
    return max(abs(value) for channel in channels for value in channel) if nframes else 0.0


def peak_amplitude(samples):
    """Maximum absolute sample across every channel and frame. Empty is 0.0."""
    return _peak_amplitude(*_require_samples(samples))


def _sample_energy(channels):
    total = 0.0
    for channel in channels:
        for value in channel:
            total += value * value
    return total


def signal_energy(samples):
    """Discrete sum of squared amplitudes over all channels and frames.

    Empty frames have energy zero. No sample interval or physical unit
    conversion is implied; the result has squared amplitude units.
    """
    channels, _nframes = _require_samples(samples)
    energy = _sample_energy(channels)
    if not math.isfinite(energy):
        raise ValueError("signal energy must be finite")
    return energy


def _rms_amplitude(channels, nframes):
    if nframes == 0:
        return 0.0
    return math.sqrt(_sample_energy(channels) / (len(channels) * nframes))


def rms_amplitude(samples):
    """Root-mean-square over every channel and frame. Empty is 0.0."""
    return _rms_amplitude(*_require_samples(samples))


def _amplitude_dbfs(amplitude):
    return None if amplitude == 0 else 20 * math.log10(amplitude)


def peak_dbfs(samples):
    """Peak level in dBFS (``20 * log10``). Silence returns ``None``, not ``-inf``."""
    return _amplitude_dbfs(peak_amplitude(samples))


def rms_dbfs(samples):
    """RMS level in dBFS (``20 * log10``). Silence returns ``None``, not ``-inf``."""
    return _amplitude_dbfs(rms_amplitude(samples))


def amplitude_levels(samples):
    """Validate channels once and return peak and RMS in amplitude and dBFS."""
    channels, nframes = _require_samples(samples)
    peak = _peak_amplitude(channels, nframes)
    rms = _rms_amplitude(channels, nframes)
    return {
        "peak_amplitude": peak,
        "rms_amplitude": rms,
        "peak_dbfs": _amplitude_dbfs(peak),
        "rms_dbfs": _amplitude_dbfs(rms),
    }


def _is_power_of_two(length):
    return length >= 1 and length & (length - 1) == 0


def _require_real_sequence(values, name="values"):
    """A single-channel sequence of finite real numbers (not channel × frame)."""
    if isinstance(values, (str, bytes)) or not hasattr(values, "__iter__"):
        raise ValueError(name + " must be a sequence of finite numbers")
    items = []
    for value in values:
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError(name + " must contain finite numbers")
        items.append(float(value))
    return items


def _require_rate(rate):
    if isinstance(rate, bool) or not isinstance(rate, int) or rate < 1:
        raise ValueError("rate must be a positive integer")
    return rate


def _require_cutoff(cutoff, rate, name="cutoff"):
    if isinstance(cutoff, bool) or not isinstance(cutoff, (int, float)) or not math.isfinite(cutoff):
        raise ValueError(name + " must be a finite number")
    nyquist = rate / 2.0
    if cutoff <= 0 or cutoff >= nyquist:
        raise ValueError(name + " must be greater than 0 and less than the Nyquist frequency (" + format(nyquist, "g") + " Hz)")
    return float(cutoff)


def _require_q(q):
    if isinstance(q, bool) or not isinstance(q, (int, float)) or not math.isfinite(q) or q <= 0:
        raise ValueError("q must be a finite number greater than 0")
    return float(q)


def _bit_reverse(index, bits):
    reversed_index = 0
    for _ in range(bits):
        reversed_index = (reversed_index << 1) | (index & 1)
        index >>= 1
    return reversed_index


def _fft_parts(real, imag):
    """In-place-style radix-2 Cooley–Tukey on parallel real/imag lists. Length is a power of 2."""
    length = len(real)
    bits = length.bit_length() - 1
    out_real = [0.0] * length
    out_imag = [0.0] * length
    for index in range(length):
        reversed_index = _bit_reverse(index, bits)
        out_real[reversed_index] = real[index]
        out_imag[reversed_index] = imag[index]
    size = 2
    while size <= length:
        half = size // 2
        angle_step = -2.0 * math.pi / size
        for start in range(0, length, size):
            for k in range(half):
                angle = angle_step * k
                wr = math.cos(angle)
                wi = math.sin(angle)
                odd_index = start + k + half
                even_index = start + k
                odd_real = out_real[odd_index]
                odd_imag = out_imag[odd_index]
                tr = wr * odd_real - wi * odd_imag
                ti = wr * odd_imag + wi * odd_real
                even_real = out_real[even_index]
                even_imag = out_imag[even_index]
                out_real[even_index] = even_real + tr
                out_imag[even_index] = even_imag + ti
                out_real[odd_index] = even_real - tr
                out_imag[odd_index] = even_imag - ti
        size *= 2
    for value in out_real:
        if not math.isfinite(value):
            raise ValueError("fft result must be finite")
    for value in out_imag:
        if not math.isfinite(value):
            raise ValueError("fft result must be finite")
    return out_real, out_imag


def _one_sided_magnitudes(bins):
    length = len(bins)
    half = length // 2 + 1
    magnitudes = []
    for real, imag in bins[:half]:
        magnitude = math.hypot(real, imag)
        if not math.isfinite(magnitude):
            raise ValueError("spectrum magnitude must be finite")
        magnitudes.append(magnitude)
    return magnitudes


_MAX_WAVELET_LENGTH = 1_048_576


def _integer_wavelet_values(values):
    """Copy bounded integer input without converting it to floating point."""
    from itertools import islice

    if isinstance(values, (str, bytes, bytearray)):
        raise ValueError("wavelet values must be an iterable of integers")
    try:
        data = list(islice(values, _MAX_WAVELET_LENGTH + 1))
    except TypeError as exc:
        raise ValueError("wavelet values must be an iterable of integers") from exc
    if len(data) > _MAX_WAVELET_LENGTH or any(type(x) is not int for x in data):
        raise ValueError("expected at most 1048576 integers, excluding bool")
    return data


def _integer_wavelet_forward(values, split):
    data = _integer_wavelet_values(values)
    width = len(data)
    while width > 1:
        data[:width] = split(data[:width])
        width = (width + 1) // 2
    return data


def _integer_wavelet_inverse(coefficients, join):
    data = _integer_wavelet_values(coefficients)
    widths = []
    width = len(data)
    while width > 1:
        widths.append(width)
        width = (width + 1) // 2
    for width in reversed(widths):
        data[:width] = join(data[:width])
    return data


def _haar_split(values):
    low, detail = [], []
    for a, b in zip(values[::2], values[1::2]):
        d = b - a
        low.append(a + d // 2)
        detail.append(d)
    if len(values) % 2:
        low.append(values[-1])
    return low + detail


def _haar_join(values):
    middle = (len(values) + 1) // 2
    restored = []
    for s, d in zip(values[:middle], values[middle:]):
        a = s - d // 2
        restored.extend((a, a + d))
    if len(values) % 2:
        restored.append(values[middle - 1])
    return restored


def integer_haar(values):
    """Full reversible 1-D integer Haar lifting transform, finest pairs first.

    For a pair (a, b), detail = b - a and low = a + detail // 2.
    Carry an unpaired final value unchanged into the next low band.
    Return the coarsest low followed by detail bands from coarse to fine.
    Length alone determines the layout; empty and singleton inputs are identities.
    Python integers are exact, and coefficients may need more bits than input.
    No padding, quantization, entropy coding or storage policy is performed.
    """
    return _integer_wavelet_forward(values, _haar_split)


def inverse_integer_haar(coefficients):
    """Restore exactly the original integer sequence from integer_haar's layout."""
    return _integer_wavelet_inverse(coefficients, _haar_join)


def _cdf53_split(values):
    even, odd = values[::2], values[1::2]
    # Whole-sample symmetric extension: reflect the missing neighbour.
    detail = [v - (even[i] + even[min(i + 1, len(even) - 1)]) // 2
              for i, v in enumerate(odd)]
    low = [v + (detail[max(0, i - 1)] + detail[min(i, len(detail) - 1)] + 2) // 4
           for i, v in enumerate(even)]
    return low + detail


def _cdf53_join(values):
    middle = (len(values) + 1) // 2
    low, detail = values[:middle], values[middle:]
    even = [v - (detail[max(0, i - 1)] + detail[min(i, len(detail) - 1)] + 2) // 4
            for i, v in enumerate(low)]
    restored = []
    for i, d in enumerate(detail):
        restored.extend((even[i], d + (even[i] + even[min(i + 1, len(even) - 1)]) // 2))
    if len(low) > len(detail):
        restored.append(even[-1])
    return restored


def integer_cdf53(values):
    """Full reversible 1-D 5/3 lifting with even-index low band and symmetric ends.

    Predict odd samples using the floor of adjacent even-sample averages;
    update even samples using floor((left_detail + right_detail + 2)/4).
    Use the same length-derived, coarsest-to-finest layout as integer_haar.
    No padding, floating point, discarded coefficients, or JPEG 2000 codestream.
    """
    return _integer_wavelet_forward(values, _cdf53_split)


def inverse_integer_cdf53(coefficients):
    """Invert integer_cdf53 exactly, including odd lengths and signed values."""
    return _integer_wavelet_inverse(coefficients, _cdf53_join)


def fft(values):
    """Forward DFT via radix-2 Cooley–Tukey.

    ``values`` is a single-channel sequence of finite real numbers, not the
    channel × frame layout. Its length must be a power of 2 (1, 2, 4, …).
    Other lengths, including 0, raise ValueError; this function does not
    zero-pad.

    Returns a list of ``[real, imag]`` bins (unnormalized, DC at index 0,
    Nyquist at ``N/2`` when ``N`` is even). The result is conjugate-symmetric.
    Every number is finite and safe for ``json.dumps(..., allow_nan=False)``.
    """
    items = _require_real_sequence(values)
    length = len(items)
    if not _is_power_of_two(length):
        raise ValueError("fft length must be a power of 2")
    imag = [0.0] * length
    real, imag = _fft_parts(items, imag)
    return [[re, im] for re, im in zip(real, imag)]


def ifft(bins):
    """Inverse DFT of full, unnormalized ``[real, imag]`` frequency bins.

    Accept 1..1,048,576 finite pairs, with a power-of-two length N and the
    same bin order as :func:`fft`. Return N ``[real, imag]`` time samples
    using exp(+2*pi*i*k*n/N) / N. Non-Hermitian spectra retain their imaginary
    component; callers must check it before selecting a real waveform.

    The existing FFT kernel is reused with conjugation and prior 1/N scaling
    to avoid avoidable intermediate overflow. This is floating-point recovery,
    not bit-exact inversion; subnormal values can underflow during scaling.
    No padding, window, missing-bin inference, or input mutation is performed.
    Magnitudes alone (including STFT output) do not contain the needed phase.
    """
    if isinstance(bins, (str, bytes, dict, set, frozenset)):
        raise ValueError("bins must be an ordered iterable of finite pairs")
    try:
        items = list(islice(iter(bins), _MAX_IFFT_LENGTH + 1))
    except TypeError as exc:
        raise ValueError("bins must be an ordered iterable of finite pairs") from exc
    length = len(items)
    if length > _MAX_IFFT_LENGTH or not _is_power_of_two(length):
        raise ValueError("ifft length must be a power of 2 in 1..1048576")
    real, imag = [], []
    for item in items:
        if isinstance(item, (str, bytes, dict, set, frozenset)):
            raise ValueError("each bin must be an ordered pair of finite numbers")
        try:
            pair = list(islice(iter(item), 3))
            if len(pair) != 2:
                raise ValueError("each bin must contain exactly two numbers")
            re, im = _require_real_sequence(pair, "each bin")
        except (TypeError, OverflowError) as exc:
            raise ValueError("each bin must contain exactly two finite numbers") from exc
        real.append(re / length)
        imag.append(-im / length)
    real, imag = _fft_parts(real, imag)
    return [[re, -im] for re, im in zip(real, imag)]


def magnitude_spectrum(samples):
    """One-sided magnitude spectrum of each channel.

    ``samples`` is channel × frame (finite values; they need not lie in
    ``[-1, 1]``). The frame count ``N`` must be a power of 2, as required by
    :func:`fft`. This function does not zero-pad.

    Returns a list of magnitude lists, one per channel. Each list has length
    ``N // 2 + 1`` and holds ``|X[k]|`` for ``k = 0..N/2`` (DC through Nyquist).
    Values are finite and nonnegative.
    """
    channels, nframes = _require_samples(samples)
    if not _is_power_of_two(nframes):
        raise ValueError("magnitude_spectrum length must be a power of 2")
    return [_one_sided_magnitudes(fft(channel)) for channel in channels]


def hann_periodic(length):
    return [0.5 - 0.5 * math.cos(2.0 * math.pi * index / length) for index in range(length)]


def stft(samples, *, rate, n_fft=256, hop=None, window="hann"):
    """Short-time Fourier transform. Returns data only (no drawing).

    ``samples`` is channel × frame. Each hop is windowed with a periodic
    Hann window of length ``n_fft`` (a power of 2, at least 2), then
    transformed with :func:`fft`. A partial tail is zero-padded to ``n_fft``.
    ``hop`` defaults to ``max(1, n_fft // 4)`` and must be a positive integer.
    ``window`` must be ``"hann"``.

    Returns a dict with ``rate``, ``n_fft``, ``hop``, ``window``,
    ``frequency`` (Hz for bins ``0..n_fft/2``), ``time`` (seconds at each
    frame start), and ``magnitude`` (channel × frame × bin). An empty
    recording (0 frames) yields empty ``time`` and empty per-channel frame
    lists. Every number is finite and safe for ``json.dumps(..., allow_nan=False)``.
    """
    rate = _require_rate(rate)
    if isinstance(n_fft, bool) or not isinstance(n_fft, int) or not _is_power_of_two(n_fft) or n_fft < 2:
        raise ValueError("n_fft must be a power of 2 and at least 2")
    if hop is None:
        hop = max(1, n_fft // 4)
    elif isinstance(hop, bool) or not isinstance(hop, int) or hop < 1:
        raise ValueError("hop must be a positive integer")
    if window != "hann":
        raise ValueError("window must be 'hann'")
    channels, nframes = _require_samples(samples)
    taper = hann_periodic(n_fft)
    frequencies = [index * rate / n_fft for index in range(n_fft // 2 + 1)]
    if nframes == 0:
        times = []
        magnitudes = [[] for _ in channels]
    else:
        starts = list(range(0, nframes, hop))
        times = [start / rate for start in starts]
        magnitudes = []
        for channel in channels:
            frames = []
            for start in starts:
                chunk = channel[start:start + n_fft]
                if len(chunk) < n_fft:
                    chunk = chunk + [0.0] * (n_fft - len(chunk))
                windowed = [value * weight for value, weight in zip(chunk, taper)]
                frames.append(_one_sided_magnitudes(fft(windowed)))
            magnitudes.append(frames)
    return {
        "rate": rate,
        "n_fft": n_fft,
        "hop": hop,
        "window": window,
        "frequency": frequencies,
        "time": times,
        "magnitude": magnitudes,
    }


def dominant_frequency(samples, *, rate):
    """Frequency in Hz of the largest one-sided magnitude bin, after mixing to mono.

    ``samples`` is channel × frame. Channels are averaged with :func:`mix_mono`.
    If the frame count is not a power of 2, the mono signal is zero-padded to
    the next power of 2. Exact silence (no frames, or every sample 0) returns
    ``None``, not ``0``. A nonzero constant (DC) returns ``0.0``. The search
    covers bins ``0..N/2`` inclusive; a tie takes the lowest frequency. The
    result is a finite float or ``None``, safe for ``json.dumps(..., allow_nan=False)``.
    """
    rate = _require_rate(rate)
    mono, nframes = _require_samples(mix_mono(samples))
    channel = mono[0]
    if nframes == 0 or all(value == 0 for value in channel):
        return None
    length = nframes
    if not _is_power_of_two(length):
        length = 1 << (length - 1).bit_length()
        channel = channel + [0.0] * (length - nframes)
    magnitudes = _one_sided_magnitudes(fft(channel))
    peak_index = 0
    peak = magnitudes[0]
    for index, magnitude in enumerate(magnitudes):
        if magnitude > peak:
            peak = magnitude
            peak_index = index
    return peak_index * rate / length


def fundamental_frequency(samples, *, rate, low=30.0, high=None, frames=32768):
    """Pitch in Hz of a sustained note: the fundamental, even when an overtone is louder (unlike
    :func:`dominant_frequency`, which answers with the loudest bin).

    ``samples`` is channel × frame, mixed to mono. Up to ``frames`` (a power of 2) frames from the note's onset are
    Hann-windowed; the period is the shortest lag in ``[rate/high, rate/low]`` whose autocorrelation is within 10 %
    of the best one (raised to k times that pitch when only every k-th harmonic of it sounds), and the answer is
    refined on the loudest of that pitch's first harmonics (its interpolated spectral peak ÷ its number). ``high``
    defaults to 5000 Hz, or half the rate when that is lower. Silence returns ``None``. The result is a finite float
    or ``None``.
    """
    rate = _require_rate(rate)
    high = min(5000.0, rate / 2) if high is None else high
    if not (isinstance(frames, int) and not isinstance(frames, bool) and frames >= 64 and _is_power_of_two(frames)):
        raise ValueError("frames must be a power of 2, at least 64")
    for name, value in (("low", low), ("high", high)):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
            raise ValueError(f"{name} must be a finite number greater than 0")
    if not low < high <= rate / 2:
        raise ValueError("low < high <= rate/2 is required")
    mono, nframes = _require_samples(mix_mono(samples))
    channel = mono[0]
    peak = max((abs(value) for value in channel), default=0.0)
    if peak == 0:
        return None
    onset = next(index for index, value in enumerate(channel) if abs(value) >= peak / 10)
    note = channel[onset:onset + frames]
    window = hann_periodic(len(note))
    length = 2 * frames                                          # zero-padded: the autocorrelation does not wrap
    real, imag = _fft_parts([value * weight for value, weight in zip(note, window)] + [0.0] * (length - len(note)),
                            [0.0] * length)
    power = [re * re + im * im for re, im in zip(real, imag)]
    correlation, _ = _fft_parts(power[:], [0.0] * length)        # Wiener–Khinchin: FFT(power) is the autocorrelation
    first, last = max(2, int(rate / high)), min(frames // 2, int(rate / low) + 1)
    best = max(correlation[first:last + 1])
    if best <= 0:
        return None
    lag = next(index for index in range(first, last + 1)
               if correlation[index] >= 0.9 * best and correlation[index] >= correlation[index - 1]
               and correlation[index] >= correlation[index + 1])
    coarse = rate / lag
    while True:                                                  # the loudest bin near each of the first harmonics
        peaks = []
        for harmonic in range(1, 11):
            centre = harmonic * coarse * length / rate
            reach = max(1, int(centre * max(0.03, 1 / lag)))     # a whole-frame lag is that coarse for a short period
            if centre + reach >= length // 2 - 1:
                break
            index = max(range(max(1, round(centre) - reach), round(centre) + reach + 1), key=power.__getitem__)
            peaks.append((power[index], harmonic, index))
        total = sum(level for level, _, _ in peaks)
        # a period of only a few frames lands between lags: if every harmonic that sounds is a multiple of k,
        # the note is k times higher than the lag said
        step = next((k for k in (5, 4, 3, 2) if sum(level for level, harmonic, _ in peaks if harmonic % k) < 1e-4 * total), 1)
        if step == 1 or not peaks:
            break
        coarse *= step
    _, harmonic, index = max(peaks, default=(0.0, 1, max(1, round(coarse * length / rate))))
    below, here, above = (math.log(max(power[index + step], 1e-300)) for step in (-1, 0, 1))
    bend = below - 2 * here + above
    return (index + (0.5 * (below - above) / bend if bend else 0.0)) * rate / length / harmonic


def pitch(frequency, *, a4=440.0):
    """The equal-tempered note nearest a frequency: ``{frequency_hz, midi, note, note_hz, cents}``.

    ``note`` is spelled with sharps and its octave (``A4``, ``C#4`` = D♭4); ``cents`` is how far ``frequency`` is
    above (+) or below (−) ``note_hz``, within ±50. ``a4`` is the tuning of A4.
    """
    for name, value in (("frequency", frequency), ("a4", a4)):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
            raise ValueError(f"{name} must be a finite number greater than 0")
    steps = 12 * math.log2(frequency / a4)
    midi = round(steps) + 69
    return {"frequency_hz": float(frequency), "midi": midi,
            "note": ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")[midi % 12] + str(midi // 12 - 1),
            "note_hz": a4 * 2 ** ((midi - 69) / 12), "cents": 100 * (steps - round(steps))}


def note_number(name):
    """MIDI number of a note name, or pitch class 0–11 of a key name.

    ``name`` is a letter A–G (either case), an optional ``#`` ``♯`` ``b`` ``♭``, and an octave −1…9: ``A4`` → 69,
    ``C-1`` → 0, ``D♭4`` = ``C#4`` → 61 (MIDI 0…127). Without the octave it names a key: ``C`` → 0, ``B♭`` = ``A#`` → 10.
    Anything else raises ValueError.
    """
    import re
    match = re.fullmatch(r"([A-Ga-g])([#b♯♭]?)(-?[0-9])?", name) if isinstance(name, str) else None
    if not match:
        raise ValueError(f"invalid note: {name}")
    step = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}[match[1].upper()] \
        + {"": 0, "#": 1, "♯": 1, "b": -1, "♭": -1}[match[2]]
    if match[3] is None:
        return step % 12
    midi = (int(match[3]) + 1) * 12 + step
    if not 0 <= midi <= 127:
        raise ValueError(f"note outside MIDI 0..127: {name}")
    return midi


def note_frequency(note, *, a4=440.0):
    """Equal-tempered frequency in Hz of a note name (``"B♭4"``) or MIDI number (69 → ``a4``)."""
    if isinstance(a4, bool) or not isinstance(a4, (int, float)) or not math.isfinite(a4) or a4 <= 0:
        raise ValueError("a4 must be a finite number greater than 0")
    if isinstance(note, str):
        if note[-1:] not in "0123456789":
            raise ValueError(f"invalid note: {note}")
        note = note_number(note)
    if isinstance(note, bool) or not isinstance(note, (int, float)) or not math.isfinite(note):
        raise ValueError("note must be a note name or a MIDI number")
    return a4 * 2 ** ((note - 69) / 12)


def _tempo(bpm):
    if type(bpm) is not int or not 30 <= bpm <= 300:
        raise ValueError("bpm must be an integer from 30 to 300")
    return bpm


def note_plan(text, bpm=120, note_unit=8, key="C", transpose=0, chords=False):
    """A track typed as tokens, as a timed score: ``[{note, midi, start_us, duration_us}]``; a rest has ``note`` None.

    ``text`` holds tokens separated by spaces or commas (at most 8192 characters), or is a list of such texts: a song's
    parts in order, whose entries then carry ``part`` (the index). 1…256 tokens in all. A token is a pitch, then
    optionally its note value as note marks that add up: ``♬`` a sixteenth, ``♪`` an eighth, ``♩`` a quarter, ``🎵`` a
    half, ``🎶`` a whole note (``C4♩♪`` is a dotted quarter); ``note_unit`` (1, 2, 4, 8 or 16) when there is none.

    - ``null`` is a rest (``-`` is left to mean a flat, as in ``m7-5``);
    - a degree of the ``key``: a roman numeral ``I``…``VII`` (a major chord) or ``i``…``vii`` (a minor one), on the major
      scale of a major key (``C``, ``B♭``, ``F#`` …) or the natural minor scale of a minor one (``Am``, ``F♯m`` …), with
      ``♭`` / ``♯`` before it for a note off the scale (``♭III``), from middle C upward;
    - typed directly: a note name with its octave (``C4``, ``D♭4``), or with ``chords`` a chord name on a key name
      (``C``, ``Am``, ``G7`` — the dominant seventh, not a G in octave 7).

    A chord, degree or name, may end in ``m``, ``6``, ``m6``, ``7``, ``m7``, ``maj7`` (``M7``, ``△7``), ``m7♭5``
    (``m7-5``, ``ø7``), ``sus2``, ``sus4``, ``add9``, ``add11``, ``dim`` (``°``), ``dim7`` (``°7``) or ``aug`` (``+``): ``6``,
    ``7``, ``add9`` and ``add11`` keep the chord's own third (``ii7`` is a minor seventh, ``Vm`` is ``v``). ``/`` or
    `` on `` then names its bass, a degree or a key name: an inversion or any other bass (``I/III``, ``I on ♭III``,
    ``C/E``).

    A degree sounds its root; with ``chords`` every chord's tones sound one after another, each for the note value: the
    bass first, under the root, then the tones that are not the bass. ``transpose`` moves the whole track by −24…24
    semitones. Times are integer microseconds at ``bpm`` (30…300), each rounded from the absolute position (not
    accumulated); a note ends exactly where the next one starts. ``note`` is spelled as typed but for the letter's case
    and ``♯`` ``♭`` (``A4`` / ``C#4`` / ``Eb4``); a moved or derived one is spelled with sharps.
    """
    import re
    _tempo(bpm)
    if type(note_unit) is not int or note_unit not in (1, 2, 4, 8, 16):
        raise ValueError("note_unit must be 1, 2, 4, 8 or 16")
    if type(transpose) is not int or not -24 <= transpose <= 24:
        raise ValueError("transpose must be an integer from -24 to 24")
    named = re.fullmatch(r"([A-Ga-g][#b♯♭]?)(m?)", key) if isinstance(key, str) else None
    if not named:
        raise ValueError(f"invalid key: {key}")
    tonic, scale = note_number(named[1]), (0, 2, 3, 5, 7, 8, 10) if named[2] else (0, 2, 4, 5, 7, 9, 11)
    texts = [text] if isinstance(text, str) else text
    if not isinstance(texts, list) or not all(isinstance(part, str) for part in texts) or sum(map(len, texts)) > 8192:
        raise ValueError("notes must be at most 8192 characters")
    parts = []
    for part in texts:
        tokens, typed = [], [token for token in re.split(r"[ \t\r\n\f\v,]+", part.replace("︎", "").replace("️", "")) if token]
        while typed:
            token = typed.pop(0)
            tokens.append(f"{tokens.pop()}/{typed.pop(0)}" if token == "on" and tokens and typed else token)
        parts.append(tokens)
    if not 1 <= sum(map(len, parts)) <= 256:
        raise ValueError("provide 1..256 notes")
    degrees, marks = ("I", "II", "III", "IV", "V", "VI", "VII"), {"♬": 1, "♪": 2, "♩": 4, "🎵": 8, "🎶": 16}
    names = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
    step, shifts = r"([♭b♯#]?)([IViv]+)", {"": 0, "♭": -1, "b": -1, "♯": 1, "#": 1}
    ending = r"(m7♭5|m7b5|m7-5|maj7|add11|add9|sus2|sus4|dim7|dim|aug|m6|m7|M7|△7|ø7|°7|m|6|7|°|\+)?"
    plan, ticks = [], 0                                       # a tick is a sixteenth note

    def at(tick):                                             # its time, rounded from the absolute position
        return (tick * 15_000_000 + bpm // 2) // bpm

    def degree(match):                                        # a roman numeral's semitones above C in the key, or None
        if match and match[2].upper() in degrees and match[2] in (match[2].upper(), match[2].lower()):
            return tonic + scale[degrees.index(match[2].upper())] + shifts[match[1]]
        return None

    for index, tokens in enumerate(parts):
        for token in tokens:
            pitch_text, valued = re.fullmatch(r"(.*?)([♬♪♩🎵🎶]*)", token).groups()
            length = sum(marks[mark] for mark in valued) or 16 // note_unit
            head, slash, bass_text = pitch_text.partition("/")
            roman = re.fullmatch(step + ending, head)
            chord, spelled = roman if degree(roman) is not None else re.fullmatch(r"([A-G][#b♯♭]?)()" + ending, head) if chords else None, None
            if pitch_text == "null":
                tones = [None]
            elif chord:
                root = 60 + (note_number(chord[1]) if chord is not roman else degree(roman))
                third = 3 if chord is roman and chord[2] == chord[2].lower() else 4
                shape = {None: (0, third, 7), "m": (0, 3, 7), "6": (0, third, 7, 9), "m6": (0, 3, 7, 9), "7": (0, third, 7, 10),
                         "m7": (0, 3, 7, 10), "maj7": (0, 4, 7, 11), "M7": (0, 4, 7, 11), "△7": (0, 4, 7, 11),
                         "m7♭5": (0, 3, 6, 10), "m7b5": (0, 3, 6, 10), "m7-5": (0, 3, 6, 10), "ø7": (0, 3, 6, 10), "sus2": (0, 2, 7), "sus4": (0, 5, 7),
                         "add9": (0, third, 7, 14), "add11": (0, third, 7, 17), "dim": (0, 3, 6), "°": (0, 3, 6),
                         "dim7": (0, 3, 6, 9), "°7": (0, 3, 6, 9), "aug": (0, 4, 8), "+": (0, 4, 8)}[chord[3]]
                tones = [root + interval for interval in shape] if chords else [root]
                if slash:
                    bass = degree(re.fullmatch(step, bass_text))
                    if bass is None and re.fullmatch(r"[A-G][#b♯♭]?", bass_text):
                        bass = note_number(bass_text)
                    if bass is None:
                        raise ValueError(f"{'unsupported chord' if chords else 'invalid note'}: {token}")
                    if chords:
                        tones = [root - ((root - bass) % 12 or 12), *(tone for tone in tones if (tone - bass) % 12)]
            elif chords:
                raise ValueError(f"unsupported chord: {token}")
            else:
                if slash or pitch_text[-1:] not in "0123456789":
                    raise ValueError(f"invalid note: {token}")
                tones = [note_number(pitch_text)]
                spelled = pitch_text[0].upper() + pitch_text[1:].replace("♯", "#").replace("♭", "b")
            for midi in tones:
                if midi is not None and not 0 <= midi + transpose <= 127:
                    raise ValueError(f"note outside MIDI 0..127: {token}")
                moved = None if midi is None else midi + transpose
                plan.append({"note": None if midi is None else spelled if spelled and not transpose
                             else names[moved % 12] + str(moved // 12 - 1), "midi": moved,
                             "start_us": at(ticks), "duration_us": at(ticks + length) - at(ticks),
                             **({} if isinstance(text, str) else {"part": index})})
                ticks += length
    return plan


def transpose_text(text, semitones):
    """Shift pitched note tokens (e.g. ``C4``, ``D♭4♩``) in ``text`` by ``semitones`` (−24…24)."""
    import re
    if not isinstance(text, str):
        raise ValueError("text must be a string")
    if type(semitones) is not int or not -24 <= semitones <= 24:
        raise ValueError("semitones must be an integer from -24 to 24")
    if semitones == 0:
        return text
    names = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
    lines = []
    for line in text.splitlines():
        prefix, sep, body = line.partition("=") if "=" in line else ("", "", line)
        out = []
        for token in re.split(r"[ \t\r\f\v,]+", body):
            if not token:
                continue
            pitch_text, valued = re.fullmatch(r"(.*?)([♬♪♩🎵🎶]*)", token).groups()
            if re.fullmatch(r"[A-Ga-g][#b♯♭]?-?\d+", pitch_text):
                moved = note_number(pitch_text) + semitones
                if not 0 <= moved <= 127:
                    raise ValueError(f"note outside MIDI 0..127: {token}")
                out.append(f"{names[moved % 12]}{moved // 12 - 1}{valued}")
            else:
                out.append(token)
        joined = " ".join(out)
        lines.append(f"{prefix.rstrip()} = {joined}".rstrip() if sep else joined)
    return "\n".join(lines) + ("\n" if text.endswith("\n") else "")


def resample(samples, ratio):
    """Play channel × frame ``ratio`` times as fast (linear interpolation): the pitch is multiplied by ``ratio`` and
    the length divided by it — how a sampler transposes a recording by ``12·log2(ratio)`` semitones."""
    if isinstance(ratio, bool) or not isinstance(ratio, (int, float)) or not math.isfinite(ratio) or ratio <= 0:
        raise ValueError("ratio must be a finite number greater than 0")
    channels, nframes = _require_samples(samples)
    count = int((nframes - 1) / ratio) + 1 if nframes else 0
    out = []
    for channel in channels:
        played = []
        for index in range(count):
            at = index * ratio
            left = int(at)
            right = min(left + 1, nframes - 1)
            played.append(channel[left] + (channel[right] - channel[left]) * (at - left))
        out.append(played)
    return out


def _rbj_biquad_coeffs(kind, rate, cutoff, q):
    """RBJ Audio EQ Cookbook biquad, returned as ``(b0, b1, b2, a1, a2)`` already divided by ``a0``.

    ``kind`` is ``"lowpass"``, ``"highpass"``, or ``"bandpass"``. Bandpass uses
    the constant-0 dB peak-gain form.
    """
    rate = _require_rate(rate)
    cutoff = _require_cutoff(cutoff, rate)
    q = _require_q(q)
    w0 = 2.0 * math.pi * cutoff / rate
    cos_w0 = math.cos(w0)
    sin_w0 = math.sin(w0)
    alpha = sin_w0 / (2.0 * q)
    if kind == "lowpass":
        b0 = (1.0 - cos_w0) / 2.0
        b1 = 1.0 - cos_w0
        b2 = (1.0 - cos_w0) / 2.0
    elif kind == "highpass":
        b0 = (1.0 + cos_w0) / 2.0
        b1 = -(1.0 + cos_w0)
        b2 = (1.0 + cos_w0) / 2.0
    else:
        b0 = alpha
        b1 = 0.0
        b2 = -alpha
    a0 = 1.0 + alpha
    a1 = -2.0 * cos_w0
    a2 = 1.0 - alpha
    coeffs = (b0, b1, b2, a0, a1, a2)
    if not all(math.isfinite(value) for value in coeffs):
        raise ValueError("filter coefficients must be finite")
    return b0 / a0, b1 / a0, b2 / a0, a1 / a0, a2 / a0


def _apply_biquad(samples, coeffs):
    b0, b1, b2, a1, a2 = coeffs
    channels, _nframes = _require_samples(samples)
    output = []
    for channel in channels:
        y = []
        x1 = 0.0
        x2 = 0.0
        y1 = 0.0
        y2 = 0.0
        for x0 in channel:
            value = b0 * x0 + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
            if not math.isfinite(value):
                raise ValueError("filter output must be finite")
            y.append(value)
            x2, x1 = x1, x0
            y2, y1 = y1, value
        output.append(y)
    return output


def lowpass(samples, *, rate, cutoff, q=1 / math.sqrt(2)):
    """RBJ biquad low-pass. ``samples`` is channel × frame.

    ``cutoff`` is in Hz and must satisfy ``0 < cutoff < rate/2``. ``q`` must
    be a finite number greater than 0 (default ``1/sqrt(2)``, one Butterworth
    section). Each channel is filtered independently from rest initial
    conditions. The result has the same layout; values stay finite but may
    leave ``[-1, 1]``.
    """
    return _apply_biquad(samples, _rbj_biquad_coeffs("lowpass", rate, cutoff, q))


def highpass(samples, *, rate, cutoff, q=1 / math.sqrt(2)):
    """RBJ biquad high-pass. ``samples`` is channel × frame.

    ``cutoff`` is in Hz and must satisfy ``0 < cutoff < rate/2``. ``q`` must
    be a finite number greater than 0 (default ``1/sqrt(2)``, one Butterworth
    section). Each channel is filtered independently from rest initial
    conditions. The result has the same layout; values stay finite but may
    leave ``[-1, 1]``.
    """
    return _apply_biquad(samples, _rbj_biquad_coeffs("highpass", rate, cutoff, q))


def bandpass(samples, *, rate, cutoff, q=1.0):
    """RBJ biquad band-pass with constant 0 dB peak gain. ``samples`` is channel × frame.

    ``cutoff`` is the center frequency in Hz and must satisfy
    ``0 < cutoff < rate/2``. ``q`` must be a finite number greater than 0
    (default 1). Each channel is filtered independently from rest initial
    conditions. The result has the same layout; values stay finite but may
    leave ``[-1, 1]``.
    """
    return _apply_biquad(samples, _rbj_biquad_coeffs("bandpass", rate, cutoff, q))



def _require_threshold_dbfs(threshold):
    if isinstance(threshold, bool) or not isinstance(threshold, (int, float)) or not math.isfinite(threshold):
        raise ValueError("threshold must be a finite number")
    return float(threshold)


def _require_min_duration(min_duration):
    if isinstance(min_duration, bool) or not isinstance(min_duration, (int, float)) or not math.isfinite(min_duration) or min_duration < 0:
        raise ValueError("min_duration must be a finite number greater than or equal to 0")
    return float(min_duration)


def _silent_frames(channels, nframes, threshold):
    """True where ``peak_dbfs`` of that one frame is ``None`` or below ``threshold``."""
    silent = []
    for index in range(nframes):
        peak = 0.0
        for channel in channels:
            value = abs(channel[index])
            if value > peak:
                peak = value
        if peak == 0.0:
            silent.append(True)
        else:
            silent.append(20 * math.log10(peak) < threshold)
    return silent


def _silence_intervals(silent, min_frames):
    intervals = []
    start = None
    for index, is_silent in enumerate(silent):
        if is_silent:
            if start is None:
                start = index
        elif start is not None:
            if index - start >= min_frames:
                intervals.append({"start": start, "end": index})
            start = None
    if start is not None and len(silent) - start >= min_frames:
        intervals.append({"start": start, "end": len(silent)})
    return intervals


def _min_silence_frames(rate, min_duration):
    return math.ceil(min_duration * rate)


def detect_silence(samples, *, rate, threshold=-40.0, min_duration=0.1):
    """Detect silent intervals in ``samples`` (channel × frame, values in ``[-1, 1]``).

    A frame is silent when ``peak_dbfs`` of that one frame (all channels) is
    ``None`` (complete silence) or strictly below ``threshold``. ``threshold``
    is in dBFS, using the same ``20 * log10`` scale as :func:`peak_dbfs`.

    Each interval is a half-open range of frames ``[start, end)``.
    ``min_duration`` is the shortest silence that is kept, in seconds: an
    interval is kept when ``(end - start) / rate >= min_duration``. A
    ``min_duration`` of 0 keeps every run of at least one silent frame.

    Returns a list of ``{"start": int, "end": int}``. A recording with 0
    frames, or silence shorter than ``min_duration``, returns an empty list.
    Complete silence that is long enough returns one interval covering the
    whole recording.
    """
    rate = _require_rate(rate)
    threshold = _require_threshold_dbfs(threshold)
    min_duration = _require_min_duration(min_duration)
    channels, nframes = _require_samples(samples)
    if nframes == 0:
        return []
    return _silence_intervals(_silent_frames(channels, nframes, threshold), _min_silence_frames(rate, min_duration))


def _trim_span(nframes, intervals):
    start = 0
    end = nframes
    if intervals and intervals[0]["start"] == 0:
        start = intervals[0]["end"]
    if intervals and intervals[-1]["end"] == nframes and intervals[-1]["start"] >= start:
        end = intervals[-1]["start"]
    return start, end


def trim_silence(samples, *, rate, threshold=-40.0, min_duration=0.1):
    """Remove leading and trailing silence of at least ``min_duration`` seconds.

    Uses the same rules as :func:`detect_silence`. Silence in the middle is
    kept. The result has the same number of channels. If the whole recording
    is silent, or the input has 0 frames, each channel is an empty list.
    """
    rate = _require_rate(rate)
    threshold = _require_threshold_dbfs(threshold)
    min_duration = _require_min_duration(min_duration)
    channels, nframes = _require_samples(samples)
    if nframes == 0:
        return [channel[:] for channel in channels]
    intervals = _silence_intervals(_silent_frames(channels, nframes, threshold), _min_silence_frames(rate, min_duration))
    start, end = _trim_span(nframes, intervals)
    return [channel[start:end] for channel in channels]



# Representative-window and level policies extracted from Portfolio's listen lab.
def uniform_noise(*, samples, seed, amplitude):
    """Deterministic uniformly distributed, bipolar sample sequence."""
    import random
    if type(samples) is not int or not 1 <= samples <= 100_000:
        raise ValueError("samples must be an integer in 1..100000")
    if type(seed) is not int:
        raise ValueError("seed must be an integer")
    if type(amplitude) not in (int, float) or not math.isfinite(amplitude) or amplitude < 0:
        raise ValueError("amplitude must be a finite nonnegative number")
    rng = random.Random(seed)
    return [rng.uniform(-amplitude, amplitude) for _ in range(samples)]


def fit_pcm(samples):
    """Keep values inside [-1, 1] so write_wav accepts them. Louder peaks are normalized to 1."""
    peak = peak_amplitude(samples)
    if peak > 1.0:
        return normalize(samples, peak=1.0)
    return [channel[:] for channel in samples]


def sounding_spans(nframes, silence):
    """Half-open frame ranges that are not in detect_silence's intervals."""
    spans = []
    cursor = 0
    for interval in silence:
        start, end = interval["start"], interval["end"]
        if start > cursor:
            spans.append({"start": cursor, "end": start})
        cursor = max(cursor, end)
    if cursor < nframes:
        spans.append({"start": cursor, "end": nframes})
    return spans


def spectrum_frequencies(*, rate, n_fft):
    """Bin centre frequencies in Hz, DC through Nyquist inclusive (k * rate / n_fft)."""
    return [index * rate / n_fft for index in range(n_fft // 2 + 1)]


def db_or_null(magnitude, floor):
    if magnitude <= 0.0:
        return None
    value = 20.0 * math.log10(magnitude)
    if not math.isfinite(value) or value < floor:
        return None
    return value



def spectrum_chunk(mono, *, rate, n_fft, threshold=-40.0):
    """n_fft samples from the middle of the longest non-silent span (zero-padded if shorter)."""
    nframes = len(mono)
    silence = detect_silence([mono], rate=rate, threshold=threshold, min_duration=0)
    sounding = sounding_spans(nframes, silence)
    if sounding:
        span = max(sounding, key=lambda item: item["end"] - item["start"])
        start, end = span["start"], span["end"]
    else:
        start, end = 0, nframes
    length = end - start
    if length >= n_fft:
        mid = start + (length - n_fft) // 2
        return mono[mid:mid + n_fft]
    return mono[start:end] + [0.0] * (n_fft - length)


def compact_spectrum(samples, *, rate, n_fft, floor=-120.0, threshold=-40.0):
    """One Hann-windowed n_fft spectrum of the loudest-sounding region.

    A 256-frame window is taken from the middle of the longest non-silent span
    (the whole clip if it is silent). A shorter span is zero-padded. y is
    ``20 * log10(|X[k]|)`` in dB, or ``None`` below floor (including
    a bin whose magnitude is 0).
    """
    mono = mix_mono(samples)[0]
    chunk = spectrum_chunk(mono, rate=rate, n_fft=n_fft, threshold=threshold)
    taper = hann_periodic(n_fft)
    windowed = [value * weight for value, weight in zip(chunk, taper)]
    magnitudes = magnitude_spectrum([windowed])[0]
    return [db_or_null(magnitude, floor) for magnitude in magnitudes]


def erb_rate(frequency_hz):
    """Glasberg & Moore (1990) ERB-rate scale in Cams for a positive frequency in Hz."""
    freq = float(frequency_hz)
    if not math.isfinite(freq) or freq <= 0.0:
        raise ValueError("frequency_hz must be a finite positive number")
    return 21.4 * math.log10(0.00437 * freq + 1.0)


def erb_to_hz(erb):
    """Inverse of ``erb_rate``: ERB-rate in Cams back to Hz."""
    cam = float(erb)
    if not math.isfinite(cam) or cam < 0.0:
        raise ValueError("erb must be finite and non-negative")
    return (10.0 ** (cam / 21.4) - 1.0) / 0.00437


def erb_bandwidth(frequency_hz):
    """Equivalent rectangular bandwidth in Hz at ``frequency_hz``."""
    freq = float(frequency_hz)
    if not math.isfinite(freq) or freq <= 0.0:
        raise ValueError("frequency_hz must be a finite positive number")
    return 24.7 * (0.00437 * freq + 1.0)


def _middle_ear_gain(frequency_hz):
    """Smooth outer/middle-ear sensitivity weight peaking near 1–3.5 kHz."""
    low_roll = (frequency_hz / 250.0) ** 2 / (1.0 + (frequency_hz / 250.0) ** 2)
    high_roll = 1.0 / (1.0 + (frequency_hz / 4500.0) ** 2)
    return math.sqrt(low_roll * high_roll)


def cochlear_bands(*, rate, channels=16, low_hz=100.0, high_hz=None):
    """ERB-spaced cochlear filterbank specification from apex (low) to base (high)."""
    rate = _require_rate(rate)
    if not isinstance(channels, int) or isinstance(channels, bool) or channels < 2:
        raise ValueError("channels must be an integer >= 2")
    low = float(low_hz)
    high = min(3800.0, 0.45 * rate) if high_hz is None else float(high_hz)
    if not math.isfinite(low) or not math.isfinite(high) or low <= 0.0 or low >= high or high >= 0.5 * rate:
        raise ValueError("low_hz and high_hz must satisfy 0 < low_hz < high_hz < rate / 2")
    erb_low, erb_high = erb_rate(low), erb_rate(high)
    step = (erb_high - erb_low) / (channels - 1)
    bands = []
    for index in range(channels):
        erb = erb_low + index * step
        center = erb_to_hz(erb)
        bw = erb_bandwidth(center)
        bands.append({
            "channel": index,
            "center_hz": center,
            "erb": erb,
            "bandwidth_hz": bw,
            "q": center / bw,
            "middle_ear_gain": _middle_ear_gain(center),
        })
    return bands


def cochlear_response(samples, *, rate, channels=16, low_hz=100.0, high_hz=None, envelope_hz=60.0, compression=20.0):
    """Model outer/middle-ear weighting, basilar-membrane ERB filtering, hair-cell rectification, and neural firing."""
    mono = mix_mono(samples)
    rate = _require_rate(rate)
    env_cutoff = float(envelope_hz)
    comp = float(compression)
    if not math.isfinite(env_cutoff) or env_cutoff <= 0.0 or env_cutoff >= 0.5 * rate:
        raise ValueError("envelope_hz must satisfy 0 < envelope_hz < rate / 2")
    if not math.isfinite(comp) or comp <= 0.0:
        raise ValueError("compression must be a finite positive number")
    bands = cochlear_bands(rate=rate, channels=channels, low_hz=low_hz, high_hz=high_hz)
    nframes = len(mono[0])
    norm = math.log1p(comp)
    results = []
    for band in bands:
        filtered = bandpass(mono, rate=rate, cutoff=band["center_hz"], q=band["q"])[0]
        gain = band["middle_ear_gain"]
        rectified = [max(0.0, value * gain) for value in filtered]
        envelope = lowpass([rectified], rate=rate, cutoff=env_cutoff)[0] if nframes else []
        rms_env = math.sqrt(sum(v * v for v in envelope) / nframes) if nframes else 0.0
        peak_env = max(envelope) if envelope else 0.0
        firing = math.log1p(comp * rms_env) / norm if rms_env > 0.0 else 0.0
        results.append({
            **band,
            "rms_env": rms_env,
            "peak_env": peak_env,
            "firing": min(1.0, firing),
            "db": db_or_null(rms_env, -120.0),
        })
    peak_channel = max(results, key=lambda item: item["firing"])["channel"] if nframes and any(r["firing"] > 0.0 for r in results) else None
    return {
        "rate": rate,
        "nframes": nframes,
        "channels": results,
        "peak_channel": peak_channel,
    }


def main(argv=None):
    import argparse
    import json
    parser = argparse.ArgumentParser(description="Analyze integer PCM WAV / AIFF signals.")
    sub = parser.add_subparsers(dest="command", required=True)
    wav_info = sub.add_parser("wav-info", help="🔊 rate, width, channels, frames and duration of a PCM WAV or AIFF file")
    wav_info.add_argument("path", help="path to a PCM WAV or AIFF file")
    levels = sub.add_parser("levels", help="🔊 peak and RMS amplitude and dBFS of a PCM WAV or AIFF file")
    levels.add_argument("path", help="path to a PCM WAV or AIFF file")
    spectrum = sub.add_parser("spectrum", help="📡 dominant frequency and a short average spectrum of a PCM WAV or AIFF file")
    spectrum.add_argument("path", help="path to a PCM WAV or AIFF file")
    spectrum.add_argument("--stft", action="store_true", help="include the full STFT (large JSON)")
    silence = sub.add_parser("silence", help="🤫 silent intervals and a trim summary of a PCM WAV or AIFF file")
    silence.add_argument("path", help="path to a PCM WAV or AIFF file")
    silence.add_argument("--threshold", type=float, default=-40.0, help="silence threshold in dBFS (default -40)")
    silence.add_argument("--min-duration", dest="min_duration", type=float, default=0.1, help="shortest silence in seconds (default 0.1)")
    note = sub.add_parser("pitch", help="🎼 the note a recording plays (its fundamental), and where a transposition lands")
    note.add_argument("path", help="path to a PCM WAV or AIFF file")
    note.add_argument("--transpose", type=float, default=0.0, help="semitones to play it higher (+) or lower (−), as a sampler would")
    note.add_argument("--a4", type=float, default=440.0, help="tuning of A4 in Hz (default 440)")
    args = parser.parse_args(argv)
    try:
        if args.command == "pitch":
            audio = read_audio(args.path)
            heard = fundamental_frequency(audio["samples"], rate=audio["rate"])
            result = {"rate": audio["rate"], "frames": len(audio["samples"][0]),
                      "pitch": None if heard is None else pitch(heard, a4=args.a4)}
            if args.transpose and heard is not None:      # play it faster / slower and listen again
                ratio = 2 ** (args.transpose / 12)
                moved = fundamental_frequency(resample(audio["samples"], ratio), rate=audio["rate"])
                result["transposed"] = {"semitones": args.transpose, "expected_hz": heard * ratio,
                                        "pitch": None if moved is None else pitch(moved, a4=args.a4)}
        elif args.command == "wav-info":
            wav = read_audio(args.path)
            nframes = len(wav["samples"][0])
            result = {
                "rate": wav["rate"],
                "sampwidth": wav["sampwidth"],
                "channels": wav["channels"],
                "frames": nframes,
                "duration": nframes / wav["rate"],
            }
        elif args.command == "levels":
            wav = read_audio(args.path)
            result = amplitude_levels(wav["samples"])
        elif args.command == "spectrum":
            wav = read_audio(args.path)
            samples = wav["samples"]
            rate = wav["rate"]
            nframes = len(samples[0])
            overview = stft(mix_mono(samples), rate=rate)
            frames = overview["magnitude"][0]
            if not frames:
                mean_magnitude = []
            else:
                bins = len(frames[0])
                count = len(frames)
                mean_magnitude = [sum(frame[index] for frame in frames) / count for index in range(bins)]
            result = {
                "rate": rate,
                "frames": nframes,
                "channels": wav["channels"],
                "dominant_frequency": dominant_frequency(samples, rate=rate),
                "n_fft": overview["n_fft"],
                "hop": overview["hop"],
                "window": overview["window"],
                "frequency": overview["frequency"],
                "mean_magnitude": mean_magnitude,
            }
            if args.stft:
                result["stft"] = stft(samples, rate=rate)
        elif args.command == "silence":
            wav = read_audio(args.path)
            samples = wav["samples"]
            rate = wav["rate"]
            nframes = len(samples[0])
            intervals = detect_silence(samples, rate=rate, threshold=args.threshold, min_duration=args.min_duration)
            start, end = _trim_span(nframes, intervals)
            result = {
                "threshold": _require_threshold_dbfs(args.threshold),
                "min_duration": _require_min_duration(args.min_duration),
                "intervals": [
                    {
                        "start": item["start"],
                        "end": item["end"],
                        "start_sec": item["start"] / rate,
                        "end_sec": item["end"] / rate,
                    }
                    for item in intervals
                ],
                "trimmed": {
                    "start": start,
                    "end": end,
                    "frames": end - start,
                    "duration": (end - start) / rate,
                },
            }
        print(json.dumps(result, allow_nan=False))
    except (ValueError, OverflowError, OSError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
