# Tingji / 听记

[简体中文](README.md) · **English**

A meeting transcription tool for Windows, Apple Silicon Macs, and Android. Transcribe audio by speaker, listen back and correct the text, then generate meeting summaries with action items.

The interface uses React and shadcn/ui, hosted by pywebview on desktop and Kotlin with the system WebView on Android. Speaker analysis runs locally. Transcription and summaries use the DeepSeek API.

## Tingji in 38 seconds

See the workflow from importing a recording to speaker transcripts, playback review, overall and per-speaker summaries, action items and exports. This portrait (9:16) video has Chinese narration and captions. All meeting content is fictional demo data.

Click **▶** in the player below to watch on this page. Unmute the player to hear the Chinese narration.

https://github.com/user-attachments/assets/5148c60d-25cf-4215-a14b-35efc48d28e6

<details>
<summary>Download the original video (optional)</summary>

[Download the 38-second introduction (MP4)](https://github.com/TonyZhang1996/tingji/releases/download/media-2026-11-17/Tingji-introduction-38s.mp4)

</details>

## Interface preview

These screenshots show the actual Windows desktop interface with fictional meeting content, roles and action items. They do not demonstrate transcription or speaker-recognition accuracy. The interface shown is in Chinese.

### Speaker transcripts and playback

Browse speech by speaker, listen to voice samples, edit speaker names and play individual segments.

![Speaker transcripts and recording playback](docs/screenshots/transcript.png)

### AI summary and action items

The summary ends with action items, owners, deadlines and references to recording timestamps.

![Action items with owners, deadlines and recording references](docs/screenshots/summary.png)

### Segment review

Listen to a segment, correct its text or speaker assignment, then mark it as reviewed.

![Editing a segment and its speaker assignment](docs/screenshots/review.png)

## Features

- **Long recordings:** automatic segmentation, immediate saving of successful segments and resumable processing. Continuing a task skips segments already completed.
- **Voice enhancement (desktop)** reduces background noise and lifts quieter speech when enabled for a new task. Transcription uses the enhanced audio. Speaker analysis and playback use the original audio.
- **Speaker review:** consistent speaker IDs throughout a recording, voice samples, editable names and corrections to text or speaker assignments.
- **History management:** delete a task from the sidebar after confirmation. Its local transcript, corrections, summary and cache are removed; the original recording is preserved. Deletion is disabled while processing.
- **Playback and exports:** jump to a segment for review; export TXT, Markdown, JSON, CSV or a segment timeline.
- **AI summaries:** include an overall summary plus each speaker's main points, explicit commitments and recording references. Long transcripts are processed in parts and merged using current speaker labels, including labels not yet manually reviewed. Only speech without a valid speaker ID is grouped separately. Action items, owners and deadlines stay at the end. Incomplete transcripts require an explicit partial-coverage choice; regenerate older reports to add speaker summaries.

Summaries use schema-constrained output through DeepSeek Responses, with speaker IDs and names supplied by the application. Malformed completed responses stay on the local machine for offline revalidation. Requesting a failed part again requires an explicit checkbox and may incur another charge.

## Getting started

### Windows installer

Download **Tingji-Setup-2.2.0-windows-x64.exe** from [GitHub Releases](https://github.com/TonyZhang1996/tingji/releases/latest), install it and launch Tingji.

The Windows installer and Android APK are released separately. The public Windows installer remains at 2.2.0. Voice enhancement, inline transcript editing and encrypted API-key storage in the updated Windows source are available by following “Running from source” below.

The installer supports 64-bit Windows 10/11 and runs on the CPU; a GPU or CUDA is not required. It includes Python, FFmpeg, the speaker-analysis dependencies and models, and automatically installs WebView2 when needed. No manual environment setup is required.

Transcription and summarization require an internet connection and **your own DeepSeek API key**. Charges apply to your DeepSeek account. The installer contains no personal API keys, recordings, transcripts or summaries.

The default installation folder is `%LOCALAPPDATA%\Programs\Tingji`. Tasks, audio caches, transcripts and summaries are stored in `%LOCALAPPDATA%\Tingji`. Uninstalling preserves this personal data; unwanted tasks can be deleted within Tingji. The current installer is not code-signed.

### Android prerelease

The current Android prerelease is **2.3.0-android.4**. The APK includes arm64-v8a and x86_64 and requires Android 8.0 or later; ARM64 phones such as the vivo X300 remain the primary target. Import an existing recording through the system picker or share menu, analyze speakers locally, then call DeepSeek directly with your own API key. Models are bundled in the APK; no Python or manual model setup is needed. The interface is in Chinese.

Use the prominent “全屏阅读” action in the transcript or summary. Scrolling naturally moves task information and tools out of view; the player has an independent collapse control. Segment previews wait for seeking and stop at the selected end. First-use onboarding lets you explicitly save your own API key for reuse on this device, or skip for now. Install updates over the existing app to retain tasks; do not uninstall first.

Download the [Tingji-2.3.0-android.4.apk](https://github.com/TonyZhang1996/tingji/releases/download/v2.3.0-android.4/Tingji-2.3.0-android.4.apk) (about 96 MB; arm64-v8a and x86_64; Android 8.0 or later). Physical vivo X300 validation is still pending. Processing time, thermals, battery use and recognition accuracy need device testing. See the [release notes](https://github.com/TonyZhang1996/tingji/releases/tag/v2.3.0-android.4) for verified results and the [Android guide](mobile/README.md#english) for use and privacy details.

**Uninstalling Android deletes app-private data.** Keep separate copies of source recordings and export important text results first. The Windows installer continues to preserve its local data on uninstall.

### Local macOS build

Run these commands from the repository root using native arm64 Python 3.11 on an Apple Silicon Mac.

```sh
python3.11 -m venv .runtime-macos
.runtime-macos/bin/python -m pip install -r requirements_macos.txt
.runtime-macos/bin/python scripts/macos/build_macos.py
open work/macos/dist/Tingji.app
```

The build downloads and verifies FFmpeg and the CAM++ model. The ad hoc signed bundle contains the interface, Python runtime and offline speaker models. You can move it to Applications. Tasks and transcription results default to `~/Library/Application Support/Tingji`.

### Connect Codex or another MCP client

The macOS app includes a local stdio MCP server. Adjust the path to match the installed app bundle.

```sh
codex mcp add tingji -- "/Applications/Tingji.app/Contents/MacOS/Tingji" --mcp
```

Other local stdio clients can use the same executable and `--mcp` argument. Use `start_analysis` to analyze speakers offline, or `start_transcription` and `start_summary` to run the paid DeepSeek steps. Poll `get_job` using the returned `job_id`, and use `read_transcript` or `read_summary` to read saved results. The server uses the desktop app's output folder and DeepSeek key saved in the macOS Keychain.

### Running from source (Windows)

You need Windows, Python 3.11, Microsoft Edge WebView2, and `ffmpeg` and `ffprobe` available on `PATH`. Alternatively, place the FFmpeg executables in the project's `bin` directory.

After cloning or downloading the repository, open PowerShell in the project directory:

```powershell
py -3.11 -m venv .runtime
.\.runtime\Scripts\python.exe -m pip install -r requirements_desktop.txt
```

This installs only the desktop dependencies. **The speaker-analysis environment and model must be prepared separately; model weights are not included.**

Speaker analysis uses Silero VAD, CAM++ and 3D-Speaker. A compatible separate Python environment needs `torch`, `torchaudio`, `soundfile`, `silero-vad`, `onnxruntime`, `numpy` and `scikit-learn`. The 3D-Speaker directory must contain `pretrained_models/campplus/campplus_cn_en_common.pt`.

Replace these example paths with your own locations, then launch from the same PowerShell window:

```powershell
$env:MEETING_SPEAKER_PYTHON = "D:\Envs\meeting-speaker\python.exe"
$env:MEETING_SPEAKER_ROOT = "D:\Models\3D-Speaker"
.\.runtime\Scripts\python.exe -X utf8 desktop.py
```

Once the dependencies are configured, you can also use `启动工具.vbs`. Use `启动工具.cmd` to retain error messages. The repository includes `web/dist`, so Node.js is not needed for normal use.

## Workflow

Choose a recording → specify the speaker count → analyze and name speakers using voice samples → enter a DeepSeek API key and transcribe → review the recording → summarize or export.

Android 2.3.0-android.4, macOS, and the updated Windows source let you save, replace or clear your API key in Settings. Save it separately on each device. The Windows source uses the current user's DPAPI, macOS uses the system Keychain, and Android uses Android Keystore. Stored credentials stay on the device, separate from settings, logs, tasks and exports. ASR is charged by uploaded audio and summaries incur separate text-model charges. Requests with an uncertain outcome are not automatically resubmitted, to avoid duplicate charges. See [DeepSeek's pricing documentation](https://api-docs.deepseek.com/quick_start/pricing/).

## Privacy and limitations

Speaker analysis runs locally. Transcription sends audio segments to DeepSeek, while summarization sends transcript text and segment timestamps. Audio caches, transcripts, corrections and summaries are stored locally; the tool does not automatically upload them to GitHub.

The `.gitignore` excludes personal settings, recordings, results, caches, credential files, runtime environments and `node_modules`. Do not force-add these files, even to a private repository.

Before committing, run `.\.runtime\Scripts\python.exe scripts/check_publish.py` to check the Git index against the source allowlist and credential patterns. Add `--ref HEAD` to inspect a commit instead. The check does not print matching secrets or read ignored recordings.

Review speaker assignments, numbers and names against the recording. Timestamps identify segments rather than individual words, and overlapping speech is not separated. A partial transcript cannot support a complete recording summary. Owners or deadlines not explicitly stated are marked as unspecified.

## Development and checks

Rebuilding the interface requires Node.js and npm:

```powershell
cd web
npm ci
npm run build
```

From the project root, run the full test suite with a Python environment containing the speaker-analysis dependencies:

```powershell
& $env:MEETING_SPEAKER_PYTHON -X utf8 -m unittest discover -s tests -v
```

Automated tests cover transcription recovery, speaker clustering, summaries, history deletion and installer privacy boundaries. They use temporary synthetic audio and simulated services, with no real paid API calls. Passing these tests does not establish recognition accuracy on real recordings.

shadcn/ui component sources and third-party notices are retained in [component sources](web/COMPONENT-SOURCES.txt) and the [shadcn/ui license](web/SHADCN-LICENSE.txt).

See the [Windows packaging guide](scripts/windows/README.md) for installer build steps, pinned dependencies and publication checks.
