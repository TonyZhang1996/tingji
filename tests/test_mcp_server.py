"""Exercise the MCP adapter with simulated paid services and real task files."""
from __future__ import annotations

import asyncio
from importlib.util import find_spec
from pathlib import Path
import tempfile
import threading
import unittest

from meeting_tool.desktop_controller import MeetingController
from meeting_tool.exports import atomic_json
from test_desktop_controller import FakeJob, create_audio
from test_desktop_summary import FakeSummaryService

if find_spec("mcp") is not None:
    from mcp.server.mcpserver.exceptions import ToolError
    from meeting_tool.mcp_server import TingjiMCP, build_server


class SavedKey:
    def is_saved(self):
        return True

    def load(self):
        return "synthetic-mcp-test-key"


@unittest.skipUnless(find_spec("mcp") is not None, "Install requirements_mcp.txt to test the MCP tools")
class MCPTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.recording = create_audio(self.root / "测试录音.wav")
        self.settings = self.root / "settings.json"
        atomic_json(self.settings, {"num_speakers": 7, "retry_uncertain": True})
        self.initial_settings = self.settings.read_bytes()
        FakeJob.calls = []
        FakeJob.entered = threading.Event()
        FakeJob.release = None
        FakeJob.echo_key_error = False
        FakeSummaryService.calls = []
        FakeSummaryService.retry_flags = []
        FakeSummaryService.entered = threading.Event()
        FakeSummaryService.release = None
        FakeSummaryService.fail = False
        FakeSummaryService.omit_people = False
        self.service = TingjiMCP(lambda: MeetingController(
            self.root, job_factory=FakeJob, summary_factory=FakeSummaryService,
            credential_store=SavedKey(), persist_settings=False,
        ))
        self.addCleanup(self.service.close)
        self.server = build_server(self.service)

    async def call(self, name, **arguments):
        result = await self.server.call_tool(name, arguments)
        self.assertFalse(result.is_error)
        self.assertNotIn(SavedKey().load(), result.model_dump_json())
        return result.structured_content

    async def wait_idle(self, job_id):
        async with asyncio.timeout(5):
            while True:
                state = await self.call("get_job", job_id=job_id)
                if not state["progress"]["running"]:
                    return state
                await asyncio.sleep(0.02)

    async def test_offline_analysis_and_paid_adapters_share_desktop_results(self):
        tools = {tool.name: tool for tool in await self.server.list_tools()}
        self.assertFalse(tools["start_analysis"].annotations.open_world_hint)
        self.assertTrue(tools["start_summary"].annotations.open_world_hint)
        self.assertNotIn("api_key", tools["start_transcription"].input_schema["properties"])

        started = await self.call("start_analysis", audio_path=str(self.recording), speaker_count=2)
        job_id = started["job_id"]
        state = await self.wait_idle(job_id)
        self.assertEqual(state["speaker_count"], 2)
        self.assertEqual(FakeJob.calls, ["analyze"])
        self.assertEqual((await self.call("list_jobs"))["items"][0]["job_id"], job_id)

        resumed = await self.call("start_transcription", job_id=job_id)
        self.assertEqual(resumed["job_id"], job_id)
        transcript = await self.wait_idle(job_id)
        self.assertEqual(transcript["status"], "complete")
        self.assertTrue(Path(transcript["exports"]["md"]).is_file())
        first = await self.call("read_transcript", job_id=job_id, limit=1)
        second = await self.call("read_transcript", job_id=job_id, offset=first["next_offset"])
        self.assertEqual(first["items"][0]["text"], "自动原文1")
        self.assertEqual(second["items"][0]["speaker"], "S2")
        self.assertIsNone(second["next_offset"])

        await self.call("start_summary", job_id=job_id)
        await self.wait_idle(job_id)
        report = await self.call("read_summary", job_id=job_id)
        self.assertEqual(report["report"]["content"]["todos"][0]["task"], "复核数字")
        self.assertTrue(Path(report["markdown_path"]).is_file())
        self.assertEqual(self.settings.read_bytes(), self.initial_settings)

    async def test_resume_rejects_changed_audio_before_calling_transcription(self):
        started = await self.call("start_analysis", audio_path=str(self.recording), speaker_count=2)
        job_id = started["job_id"]
        await self.wait_idle(job_id)
        create_audio(self.recording, seconds=7)
        with self.assertRaisesRegex(ToolError, "录音或处理版本已变化"):
            await self.call("start_transcription", job_id=job_id)
        self.assertEqual(FakeJob.calls, ["analyze"])
