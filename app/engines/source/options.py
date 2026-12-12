from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ImportOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")
    recursive: bool = True
    duplicate_policy: Literal["reference", "keep"] = "reference"
    max_archive_depth: int = Field(default=2, ge=0, le=10)
    max_files: int = Field(default=10000, ge=1)
    max_file_size_mb: int = Field(default=512, ge=1)
    max_total_mb: int = Field(default=8192, ge=1)
    max_pixels: int = Field(default=40000000, ge=1)
    max_compression_ratio: int = Field(default=1000, ge=1)
    pdf_dpi: int = Field(default=150, ge=36, le=600)
    min_free_mb: int = Field(default=1024, ge=0)
