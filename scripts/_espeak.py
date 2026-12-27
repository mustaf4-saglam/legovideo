"""Isolated synchronous eSpeak NG worker. Read UTF-8 JSON from the parent on stdin."""

import ctypes as c
import json
import sys
import wave


class Event(c.Structure):
    """espeak_EVENT from speak_lib.h, including the eight-byte phoneme union."""

    _fields_ = [
        ("type", c.c_int), ("identifier", c.c_uint), ("position", c.c_int),
        ("length", c.c_int), ("ms", c.c_int), ("sample", c.c_int),
        ("user_data", c.c_void_p), ("phoneme", c.c_char * 8),
    ]


def synthesize(request):
    api = c.CDLL(request["library"])
    callback_type = c.CFUNCTYPE(c.c_int, c.POINTER(c.c_short), c.c_int, c.POINTER(Event))
    api.espeak_Initialize.argtypes = [c.c_int, c.c_int, c.c_char_p, c.c_int]
    api.espeak_SetSynthCallback.argtypes = [callback_type]
    api.espeak_SetSynthCallback.restype = None
    api.espeak_SetVoiceByName.argtypes = [c.c_char_p]
    api.espeak_SetParameter.argtypes = [c.c_int, c.c_int, c.c_int]
    api.espeak_Synth.argtypes = [
        c.c_char_p, c.c_size_t, c.c_uint, c.c_int, c.c_uint, c.c_uint, c.c_void_p, c.c_void_p,
    ]
    # Synchronous memory output with phoneme events, IPA strings and DONT_EXIT.
    sample_rate = api.espeak_Initialize(2, 0, None, 1 | 2 | 0x8000)
    if sample_rate <= 0:
        raise RuntimeError("eSpeak NG voice data could not be loaded.")
    samples, events = bytearray(), []

    @callback_type
    def collect(buffer, count, batch):
        if buffer and count > 0:
            samples.extend(c.string_at(buffer, count * 2))
        for event in batch:
            if event.type == 0:
                break
            if event.type == 7:  # espeakEVENT_PHONEME
                events.append((event.sample, event.phoneme.decode("utf-8", errors="replace")))
        return 0

    try:
        api.espeak_SetSynthCallback(collect)
        if api.espeak_SetVoiceByName(request["voice"].encode()):
            raise ValueError(f"Voice is not installed: {request['voice']}")
        for parameter, value in ((1, request["rate"]), (3, request["pitch"])):
            if api.espeak_SetParameter(parameter, value, 0):
                raise ValueError(f"Invalid speech parameter {parameter}: {value}")
        text = request["text"].encode("utf-8")
        if api.espeak_Synth(text, len(text) + 1, 0, 1, 0, 1, None, None):
            raise RuntimeError("Speech synthesis failed.")
    finally:
        api.espeak_Terminate()
    if not samples or not any(symbol for _, symbol in events):
        raise RuntimeError("No speech or phoneme events produced.")
    with wave.open(request["output"], "wb") as wav:
        wav.setparams((1, 2, sample_rate, 0, "NONE", "not compressed"))
        wav.writeframes(samples)
    return events


if __name__ == "__main__":
    print(json.dumps(synthesize(json.load(sys.stdin))))
