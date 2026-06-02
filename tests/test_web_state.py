from karasolve.web.state import State

def test_download_status_defaults_to_idle():
    s = State()
    assert s.get_download_status("base") == "idle"

def test_download_status_round_trip():
    s = State()
    s.set_download_status("base", "downloading")
    assert s.get_download_status("base") == "downloading"
    s.set_download_status("base", "idle")
    assert s.get_download_status("base") == "idle"

def test_transcription_result_initially_none():
    s = State()
    assert s.transcription_result is None

def test_transcription_result_stored():
    s = State()
    s.transcription_result = {"words": [{"text": "hello", "dur": 0.4, "speaker": 1}]}
    assert s.transcription_result["words"][0]["text"] == "hello"
