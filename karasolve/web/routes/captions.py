from __future__ import annotations
import logging
import shutil
from typing import Any
import json as _json
from fastapi import APIRouter, HTTPException, Form, UploadFile, File

log = logging.getLogger(__name__)
from pydantic import BaseModel

from karasolve import resolve_bridge
from karasolve.models import RunContext, Settings, Word
from karasolve.pipeline import audio, cache, transcription, segmentation, writer, alignment
from karasolve.web.state import State

_TEXT_PLUS_TYPES = {"Fusion Title"}


class TranscribePayload(BaseModel):
    audio_track_index: int
    video_track_index: int
    template_name: str
    whisper_model: str
    max_words_per_line: int
    max_lines: int
    strip_punctuation: bool
    highlight_spoken_word: bool
    highlight_pre_pad_ms: int = 0
    highlight_post_pad_ms: int = 0
    speaker_count: int
    speaker_base_colors: list[list[float]]
    speaker_highlight_colors: list[list[float]]
    language: str = "auto"


class WordEdit(BaseModel):
    text: str
    start_sec: float
    dur: float
    speaker: int


class ApplyPayload(BaseModel):
    words: list[WordEdit]
    settings: TranscribePayload


class RealignWord(BaseModel):
    text: str
    speaker: int


class RealignPayload(BaseModel):
    words: list[RealignWord]


def make_router(state: State) -> APIRouter:
    router = APIRouter()

    @router.get("/api/timeline-info")
    def timeline_info_endpoint() -> dict[str, Any]:
        try:
            rc = resolve_bridge.connect()
            tl = rc.timeline

            audio_count = tl.GetTrackCount("audio") or 0
            audio_tracks = []
            for i in range(1, audio_count + 1):
                name = tl.GetTrackName("audio", i) or f"Track {i}"
                audio_tracks.append({"index": i, "label": f"Track {i} — {name}" if name != f"Track {i}" else f"Track {i}"})

            video_count = tl.GetTrackCount("video") or 0
            video_tracks = []
            for i in range(1, video_count + 1):
                name = tl.GetTrackName("video", i) or f"Video Track {i}"
                video_tracks.append({"index": i, "label": f"V{i} — {name}" if name != f"Video Track {i}" else f"V{i}"})

            templates = _find_templates(rc.media_pool)
            template_names = [t.GetName() for t in templates]

            return {
                "audio_tracks": audio_tracks,
                "video_tracks": video_tracks,
                "templates": template_names,
            }
        except Exception as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc

    @router.post("/api/transcribe")
    def transcribe_endpoint(payload: TranscribePayload) -> dict[str, Any]:
        try:
            rc = resolve_bridge.connect()
            templates = _find_templates(rc.media_pool)
            if not templates:
                raise HTTPException(status_code=422, detail="No Text+ template found in Media Pool root")

            template_map = {t.GetName(): t for t in templates}
            template_item = template_map.get(payload.template_name) or templates[0]

            settings = _settings_from_payload(payload, template_item)
            ctx = RunContext(
                resolve=rc.resolve, project=rc.project,
                timeline=rc.timeline, media_pool=rc.media_pool,
                settings=settings,
            )

            wav_path, temp_dir = audio.extract_audio(ctx)
            state.wav_path = wav_path
            state.last_model = settings.whisper_model
            try:
                words = cache.load(wav_path, settings.whisper_model, settings.strip_punctuation)
                if words is None:
                    words, detected_lang = transcription.transcribe(wav_path, settings)
                    state.last_language = detected_lang
                    cache.save(wav_path, settings.whisper_model, settings.strip_punctuation, words)

                if settings.speaker_count > 1:
                    from karasolve.pipeline import diarization as _diarization
                    _diarization.assign_speakers(words, wav_path, settings.speaker_count)
            finally:
                if temp_dir is not None:
                    try:
                        shutil.rmtree(temp_dir)
                    except Exception:
                        pass

            word_list = [
                {
                    "text": w.text,
                    "start_sec": w.start_sec,
                    "end_sec": w.end_sec,
                    "dur": w.end_sec - w.start_sec,
                    "speaker": _speaker_to_int(getattr(w, "speaker", None)),
                }
                for w in words
            ]

            state.transcription_result = {
                "words": word_list,
                "settings_snapshot": payload.model_dump(),
            }
            return {"words": word_list}
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc

    @router.post("/api/apply")
    def apply_endpoint(payload: ApplyPayload) -> dict[str, Any]:
        try:
            if state.transcription_result is None:
                raise HTTPException(status_code=409, detail="No transcription result — run Transcribe first")

            rc = resolve_bridge.connect()
            templates = _find_templates(rc.media_pool)
            if not templates:
                raise HTTPException(status_code=422, detail="No Text+ template found in Media Pool root")

            template_map = {t.GetName(): t for t in templates}
            template_item = template_map.get(payload.settings.template_name) or templates[0]

            rebuilt: list[Word] = []
            for we in payload.words:
                w = Word(text=we.text, start_sec=we.start_sec, end_sec=we.start_sec + we.dur)
                w.speaker = f"SPEAKER_{we.speaker - 1:02d}"
                rebuilt.append(w)

            settings = _settings_from_payload(payload.settings, template_item)
            ctx = RunContext(
                resolve=rc.resolve, project=rc.project,
                timeline=rc.timeline, media_pool=rc.media_pool,
                settings=settings,
            )

            captions = segmentation.segment(rebuilt, settings)
            placed = writer.write_captions(captions, ctx)
            return {"placed": placed, "total": len(captions)}
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc

    @router.post("/api/realign")
    def realign_endpoint(payload: RealignPayload) -> dict[str, Any]:
        try:
            if state.wav_path is None or not state.wav_path.exists():
                raise HTTPException(
                    status_code=409,
                    detail="Audio cache missing — re-transcribe first",
                )

            language = state.last_language or "en"
            word_texts = [w.text for w in payload.words]
            aligned = alignment.align(state.wav_path, word_texts, state.last_model, language)

            word_list = [
                {
                    "text": aw.text,
                    "start_sec": aw.start_sec,
                    "end_sec": aw.end_sec,
                    "dur": aw.end_sec - aw.start_sec,
                    "speaker": rw.speaker,
                }
                for aw, rw in zip(aligned, payload.words)
            ]
            return {"words": word_list}
        except HTTPException:
            raise
        except FileNotFoundError as exc:
            log.error("[realign] %s", exc)
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except ValueError as exc:
            log.error("[realign] %s", exc)
            raise HTTPException(status_code=500, detail=str(exc)) from exc
        except Exception as exc:
            log.exception("[realign] unexpected error")
            raise HTTPException(status_code=500, detail=str(exc)) from exc

    @router.post("/api/import-srt")
    async def import_srt_endpoint(
        file: UploadFile = File(...),
        settings_json: str = Form(...),
    ) -> dict[str, Any]:
        try:
            from karasolve.pipeline import srt_parser
            content = await file.read()
            srt_text = content.decode("utf-8", errors="replace")
            word_texts = srt_parser.parse(srt_text)
            if not word_texts:
                raise HTTPException(status_code=422, detail="No words found in SRT file")

            payload = TranscribePayload(**_json.loads(settings_json))

            rc = resolve_bridge.connect()
            templates = _find_templates(rc.media_pool)
            if not templates:
                raise HTTPException(status_code=422, detail="No Text+ template found in Media Pool root")

            template_map = {t.GetName(): t for t in templates}
            template_item = template_map.get(payload.template_name) or templates[0]
            settings = _settings_from_payload(payload, template_item)
            ctx = RunContext(
                resolve=rc.resolve, project=rc.project,
                timeline=rc.timeline, media_pool=rc.media_pool,
                settings=settings,
            )

            wav_path, temp_dir = audio.extract_audio(ctx)
            state.wav_path = wav_path
            state.last_model = settings.whisper_model
            state.last_language = None

            try:
                lang = settings.language or "en"
                aligned = alignment.align(wav_path, word_texts, settings.whisper_model, lang)
                state.last_language = lang

                if settings.speaker_count > 1:
                    from karasolve.pipeline import diarization as _diarization
                    _diarization.assign_speakers(aligned, wav_path, settings.speaker_count)
            finally:
                if temp_dir is not None:
                    try:
                        shutil.rmtree(temp_dir)
                    except Exception:
                        pass

            word_list = [
                {
                    "text": w.text,
                    "start_sec": w.start_sec,
                    "end_sec": w.end_sec,
                    "dur": w.end_sec - w.start_sec,
                    "speaker": _speaker_to_int(getattr(w, "speaker", None)),
                }
                for w in aligned
            ]

            state.transcription_result = {
                "words": word_list,
                "settings_snapshot": payload.model_dump(),
            }
            return {"words": word_list}
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc

    return router


def _settings_from_payload(payload: TranscribePayload, template_item: Any) -> Settings:
    return Settings(
        audio_track_index=payload.audio_track_index,
        video_track_index=payload.video_track_index,
        template_item=template_item,
        whisper_model=payload.whisper_model,
        max_words_per_line=payload.max_words_per_line,
        max_lines=payload.max_lines,
        strip_punctuation=payload.strip_punctuation,
        highlight_spoken_word=payload.highlight_spoken_word,
        highlight_pre_pad_ms=payload.highlight_pre_pad_ms,
        highlight_post_pad_ms=payload.highlight_post_pad_ms,
        speaker_count=payload.speaker_count,
        speaker_base_colors=[tuple(c) for c in payload.speaker_base_colors],
        speaker_highlight_colors=[tuple(c) for c in payload.speaker_highlight_colors],
        language=None if payload.language == "auto" else payload.language,
    )


def _speaker_to_int(speaker: str | None) -> int:
    """Convert a speaker label to a 1-based integer index for the frontend.

    Diarization produces "SPEAKER_00", "SPEAKER_01", … (0-based).
    No diarization leaves speaker as None or already an int.
    """
    if speaker is None:
        return 1
    if isinstance(speaker, int):
        return max(1, speaker)
    # "SPEAKER_00" → 1, "SPEAKER_01" → 2, …
    if isinstance(speaker, str) and "_" in speaker:
        try:
            return int(speaker.rsplit("_", 1)[-1]) + 1
        except ValueError:
            pass
    try:
        return max(1, int(speaker))
    except (ValueError, TypeError):
        return 1


def _find_templates(media_pool: Any) -> list[Any]:
    root = media_pool.GetRootFolder()
    clips = root.GetClipList() or []
    return [c for c in clips if c.GetClipProperty("Type") in _TEXT_PLUS_TYPES]
