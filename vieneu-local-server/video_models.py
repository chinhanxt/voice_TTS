from typing import Optional

from pydantic import BaseModel, Field, field_validator, model_validator


class VideoSegment(BaseModel):
    id: str = Field(pattern=r"^seg_[0-9]{4}$")
    start: float = Field(ge=0)
    end: float = Field(gt=0)
    speed: Optional[float] = Field(default=None, ge=0.5, le=2.0)
    source_text: str = Field(default="")
    vi_text: str = Field(default="")

    @model_validator(mode="after")
    def validate_time_order(self):
        if self.end <= self.start:
            raise ValueError("segment end must be greater than start")
        return self


class VideoAnalyzeResponse(BaseModel):
    job_id: str
    language: str
    language_name: Optional[str] = None
    duration_seconds: Optional[float] = None
    segments: list[VideoSegment]


class VideoRenderRequest(BaseModel):
    job_id: str = Field(min_length=1)
    segments: list[VideoSegment] = Field(min_length=1)
    voice_id: Optional[str] = None
    device: str = "auto"
    batch_size: int = Field(default=32, ge=1, le=32)
    max_chars_per_chunk: int = Field(default=800, ge=80, le=5000)
    crossfade_ms: int = Field(default=50, ge=0, le=500)
    temperature: float = Field(default=0.8, ge=0.1, le=2.0)
    top_k: int = Field(default=25, ge=1, le=200)
    top_p: float = Field(default=0.95, ge=0.05, le=1.0)
    repetition_penalty: float = Field(default=1.2, ge=0.5, le=3.0)
    timing_min_speed: float = Field(default=0.85, ge=0.5, le=1.0)
    timing_max_speed: float = Field(default=1.15, ge=1.0, le=2.0)

    @field_validator("segments")
    @classmethod
    def require_non_empty_vietnamese_text(cls, segments):
        if not any(item.vi_text.strip() for item in segments):
            raise ValueError("at least one segment must contain Vietnamese text")
        return segments

    @model_validator(mode="after")
    def validate_timing_speed_order(self):
        if self.timing_min_speed > self.timing_max_speed:
            raise ValueError("timing_min_speed must be less than or equal to timing_max_speed")
        previous = None
        for index, segment in enumerate(self.segments):
            if previous is not None and segment.start < previous.end:
                raise ValueError(
                    f"frame {index + 1} starts before frame {index} ends"
                )
            previous = segment
        return self


class VideoRenderResponse(BaseModel):
    video_url: str
    filename: str
    duration_seconds: Optional[float] = None
    elapsed_seconds: float
    segments_count: int
