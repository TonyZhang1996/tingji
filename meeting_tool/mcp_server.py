"""Local stdio access to Tingji's existing meeting workflow."""
from __future__ import annotations

from dataclasses import dataclass
from functools import wraps
from pathlib import Path
from threading import RLock
from typing import Annotated, Any, Callable

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

from .desktop_controller import EXPORT_FILES, MeetingController, create_app_controller
from .version import __version__


PageOffset = Annotated[int, Field(ge=0)]
PageLimit = Annotated[int, Field(ge=1, le=100)]
SpeakerCount = Annotated[int, Field(ge=0, le=20)]


def page(items: list, offset: int, limit: int) -> dict:
    end = min(offset + limit, len(items))
    return {"items": items[offset:end], "total": len(items), "offset": offset,
            "next_offset": end if end < len(items) else None}


@dataclass(frozen=True)
class ActiveJob:
    job_id: str
    operation: str
    controller: MeetingController

    def status(self) -> dict:
        return {"job_id": self.job_id, "operation": self.operation, **self.controller.task_status()}


class TingjiMCP:
    def __init__(self, controller_factory: Callable[[], MeetingController]):
        self._controller_factory = controller_factory
        self._lock = RLock()
        self._active: ActiveJob | None = None

    def _idle_controller(self) -> MeetingController:
        if self._active and self._active.controller.task_status()["running"]:
            raise ValueError(f"听记正在处理任务 {self._active.job_id}，可调用 get_job 查看进度。")
        return self._controller_factory()

    def _start_recording(self, *, analyze: bool, audio_path: str | None, job_id: str | None = None,
                         speaker_count: int | None, enhance_voice: bool | None,
                         retry_uncertain: bool = False) -> dict:
        if (audio_path is None) == (job_id is None):
            raise ValueError("请提供录音的绝对路径 audio_path 或已有任务的 job_id。")
        with self._lock:
            controller = self._idle_controller()
            if job_id is not None:
                if speaker_count is not None or enhance_voice is not None:
                    raise ValueError("已有任务会沿用原人物与人声增强设置。需要调整时请指定录音路径。")
                controller.dispatch("select_job", {"id": job_id})
            else:
                path = Path(audio_path).expanduser()
                if not path.is_absolute():
                    raise ValueError("请提供本机录音的绝对路径。")
                controller.select_audio(path, new_task=True)
                controller.dispatch("config", {"num_speakers": speaker_count if speaker_count is not None else 0})
                if enhance_voice:
                    controller.dispatch("set_voice_enhancement", {"enhance_voice": True})
            if not analyze:
                controller.dispatch("config", {"retry_uncertain": retry_uncertain})
            started = controller.start_recording(analyze, expected_job_id=job_id)
            self._active = ActiveJob(started, "analysis" if analyze else "transcription", controller)
            return self._active.status()

    def _active_for(self, job_id: str) -> ActiveJob | None:
        with self._lock:
            return self._active if self._active and self._active.job_id == job_id else None

    def _read_job(self, job_id: str) -> tuple[dict, Path, ActiveJob | None]:
        active = self._active_for(job_id)
        controller = active.controller if active else self._controller_factory()
        job, folder = controller.read_job(job_id)
        return job, folder, active

    def list_jobs(self, offset: PageOffset = 0, limit: PageLimit = 20) -> dict[str, Any]:
        """分页列出本机听记任务，包括桌面版已有的任务。"""
        jobs = self._controller_factory().list_jobs()
        for job in jobs:
            job["job_id"] = job.pop("id")
        return page(jobs, offset, limit)

    def start_analysis(self, audio_path: str, speaker_count: SpeakerCount = 0,
                       enhance_voice: bool = False) -> dict[str, Any]:
        """离线分析本机录音。speaker_count 为 0 时自动判断。返回 job_id，请用 get_job 查看进度。"""
        return self._start_recording(analyze=True, audio_path=audio_path, speaker_count=speaker_count,
                                     enhance_voice=enhance_voice)

    def start_transcription(self, audio_path: str | None = None, job_id: str | None = None,
                            speaker_count: SpeakerCount | None = None, enhance_voice: bool | None = None,
                            retry_uncertain: bool = False) -> dict[str, Any]:
        """按文件路径开始转写，或按 job_id 续传。音频会发给 DeepSeek 计费，使用听记已保存的 API Key。

        成功段直接复用。retry_uncertain 会重传上次结果不明的片段，可能重复计费。
        """
        return self._start_recording(analyze=False, audio_path=audio_path, job_id=job_id,
                                     speaker_count=speaker_count, enhance_voice=enhance_voice,
                                     retry_uncertain=retry_uncertain)

    def start_summary(self, job_id: str, allow_partial: bool = False, retry_failed: bool = False) -> dict[str, Any]:
        """把转写文字发送给 DeepSeek 生成计费总结，用 get_job 查看进度。

        allow_partial 允许只总结已有文字，retry_failed 会重试此前返回格式错误的部分。
        """
        with self._lock:
            controller = self._idle_controller()
            controller.dispatch("select_job", {"id": job_id})
            controller.summarize(allow_partial=allow_partial, retry_failed=retry_failed)
            self._active = ActiveJob(job_id, "summary", controller)
            return self._active.status()

    def get_job(self, job_id: str) -> dict[str, Any]:
        """查看听记任务状态、当前进度、人物信息及已有导出文件的本机路径。"""
        job, folder, active = self._read_job(job_id)
        fields = ("title", "source_path", "duration_seconds", "speaker_count", "speaker_names", "status",
                  "done_count", "segment_count", "old_version", "warnings", "enhance_voice", "estimated_cost_yuan")
        return {"job_id": job_id, **{field: job[field] for field in fields},
                "progress": active.status() if active else None,
                "summary_status": job["ai_summary"]["status"],
                "result_dir": str(folder),
                "exports": {fmt: str(folder / filename) for fmt, filename in EXPORT_FILES.items()
                            if job["exports"][fmt]["available"]}}

    def read_transcript(self, job_id: str, offset: PageOffset = 0, limit: PageLimit = 20) -> dict[str, Any]:
        """分页读取带时间和人物的转写，包含听记中已经保存的校对结果。"""
        job, _, _ = self._read_job(job_id)
        result = page(job["segments"], offset, limit)
        fields = ("id", "index", "start", "end", "speaker", "speaker_name", "text", "state", "reviewed", "uncertain")
        result["items"] = [{field: row.get(field) for field in fields} for row in result["items"]]
        return {"job_id": job_id, "complete": job["complete"], **result}

    def read_summary(self, job_id: str) -> dict[str, Any]:
        """读取已保存的 AI 总结与待办，并返回 Markdown 导出路径。"""
        job, folder, _ = self._read_job(job_id)
        summary = job["ai_summary"]
        markdown = folder / "AI总结.md"
        report = summary["report"]
        if report:
            report = {field: report.get(field) for field in ("title", "created_at", "coverage", "content", "model")}
        return {"job_id": job_id, "status": summary["status"], "stale": summary["stale"],
                "report": report, "markdown_path": str(markdown) if markdown.is_file() else None}

    def cancel_job(self, job_id: str) -> dict[str, Any]:
        """暂停本次 MCP 连接启动的任务，保留已处理的结果供续传。"""
        active = self._active_for(job_id)
        if active is None:
            raise ValueError("此连接只能暂停由它启动的任务。")
        active.controller.cancel()
        return active.status()

    def close(self):
        if self._active:
            self._active.controller.close(timeout=5)


def build_server(service: TingjiMCP) -> MCPServer:
    server = MCPServer("tingji", title="听记", version=__version__, log_level="WARNING",
                       instructions="听记处理本机录音。启动处理后用 job_id 查询进度。"
                                    "人物分析在本机完成，文字转写和 AI 总结使用已保存的 DeepSeek API Key。")

    def register(method, annotations):
        @wraps(method)
        def call(**kwargs):
            try:
                return method(**kwargs)
            except (ValueError, RuntimeError, OSError) as exc:
                raise ToolError(str(exc)) from None
        server.add_tool(call, annotations=annotations, structured_output=True)

    read_only = ToolAnnotations(readOnlyHint=True, openWorldHint=False)
    local_write = ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=False)
    provider_call = ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=True)
    for method in (service.list_jobs, service.get_job, service.read_transcript, service.read_summary):
        register(method, read_only)
    for method in (service.start_analysis, service.cancel_job):
        register(method, local_write)
    for method in (service.start_transcription, service.start_summary):
        register(method, provider_call)
    return server


def main() -> int:
    service = TingjiMCP(lambda: create_app_controller(persist_settings=False))
    try:
        build_server(service).run(transport="stdio")
    finally:
        service.close()
    return 0
