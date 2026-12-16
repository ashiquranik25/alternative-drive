<h1 align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/altdrive-logo-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="assets/altdrive-logo-light.png">
    <img src="assets/altdrive-logo-light.png" alt="Alternative Drive" width="360">
  </picture>
</h1>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue" alt="License: MIT"></a>
  <img src="https://img.shields.io/badge/Windows-10%2B-0078D4?logo=windows11&logoColor=white" alt="Windows 10 or later">
  <img src="https://img.shields.io/badge/Linux-X11%20%26%20Wayland-FCC624?logo=linux&logoColor=black" alt="Linux: X11 and Wayland">
  <img src="https://img.shields.io/badge/macOS-14%2B-black?logo=apple" alt="macOS 14 or later">
</p>

<p align="center"><b>The open-source voice-and-screen agent for Windows, Linux and macOS. Talk, it clicks.</b></p>

<p align="center">
  <a href="https://buymeacoffee.com/ashiquranik"><img src="https://img.shields.io/badge/Buy%20Me%20a%20Coffee-support%20this%20project-FFDD00?style=for-the-badge&logo=buymeacoffee&logoColor=black" alt="Buy Me a Coffee"></a>
</p>

**Alternative Drive** is a voice-and-screen computer-use agent for **Windows**, **Linux** and **macOS**, with an optional native menu-bar app on macOS. It works with any model you choose: OpenAI, Anthropic, Google Gemini, OpenRouter, DeepSeek, a local model through Ollama / LM Studio / vLLM, or your ChatGPT plan through the Codex CLI. It streams your screen, starts acting while you are still talking, and hands quick judgments to a fast decision model so the big model only plans.

It is a cross-platform fork of [Freefall](https://github.com/walidboulanouar/freefall) (MIT). Everything is local-first: there is no telemetry, keys stay in your environment or OS keychain, and **dry-run** — plans every step and touches nothing — is the default everywhere.

- **Website & guides:** <https://ashiqurrahmananik.github.io/alternative-drive/>
- **Windows guide:** <https://ashiqurrahmananik.github.io/alternative-drive/windows/>
- **Linux guide:** <https://ashiqurrahmananik.github.io/alternative-drive/linux/>
- **macOS guide:** <https://ashiqurrahmananik.github.io/alternative-drive/macos/>
- **Privacy:** <https://ashiqurrahmananik.github.io/alternative-drive/privacy/>

## Platform support

| | Windows 10/11 | Linux (X11 & Wayland) | macOS 14+ |
|---|---|---|---|
| Python brain (`altdrive` CLI, `serve`, `mcp`) | Yes | Yes | Yes |
| Native client | `altdrive-windows` (Rust) | `altdrive-linux` (Rust) | `AlternativeDrive.app` (SwiftUI menu bar) |
| Screen capture | Windows.Graphics.Capture | X11 Composite; Wayland ScreenCast portal + PipeWire | ScreenCaptureKit |
| Accessibility | UI Automation | AT-SPI over D-Bus | macOS Accessibility API |
| Dry-run, guide, background | Yes | Yes | Yes |
| Drive (real pointer & keyboard) | `--mode drive --consent` | `--mode drive --consent` | In-app consent |
| Private mode (one bound app) | Yes | Yes | Yes |
| Voice input | Text mode in client; brain supports WAV / mic | Text mode in client; brain supports WAV / mic | Push to talk + local speech |
| Install | `scripts\install.ps1` | `scripts/install.sh` | `make app` / `scripts/install.sh` |

The brain and the native Windows and Linux clients are tested on all three operating systems in CI. The macOS app is built and tested on macOS runners. Packaged installers (MSI/MSI build script, AppImage build script, DMG) exist in the repo as build scripts; source installs below are the supported path today.

## Install

You need Git and Python 3.11+ (or [uv](https://docs.astral.sh/uv/), which can fetch Python for you). The Windows and Linux clients additionally need Rust 1.85+ through [rustup](https://rustup.rs/) (with the MSVC toolchain on Windows). No API key is needed to try the demo.

### Windows (PowerShell)

```powershell
git clone https://github.com/ashiqurrahmananik/alternative-drive
cd alternative-drive
.\scripts\install.ps1
```

Or in one line without cloning by hand:

```powershell
irm https://ashiqurrahmananik.github.io/alternative-drive/install.ps1 -OutFile install.ps1
.\install.ps1
```

`install.ps1` creates `.venv`, installs the brain with pinned dependencies, builds `clients\target\release\altdrive-windows.exe` and checks that `altdrive` runs. Pass `-SkipClient` to install only the brain, or `-DebugClient` for a faster debug build. Nothing is installed system-wide and PATH is not changed. If PowerShell blocks local scripts, run it with `powershell -ExecutionPolicy Bypass -File .\scripts\install.ps1` (or use `irm ... | iex` for the one-line version).

### Linux (X11 or Wayland)

```bash
git clone https://github.com/ashiqurrahmananik/alternative-drive
cd alternative-drive
scripts/install.sh
```

Or in one line:

```bash
curl -fsSL https://ashiqurrahmananik.github.io/alternative-drive/install.sh | sh
```

`scripts/install.sh` creates `.venv`, installs the brain with pinned dependencies, builds `clients/target/release/altdrive-linux` and checks that `altdrive` runs. Pass `--brain` to install only the brain, `--debug` for a debug build, or `--pipewire` to build Wayland capture through PipeWire (needs `libpipewire-0.3-dev` and `clang`).

### macOS 14 or later

```bash
git clone https://github.com/ashiqurrahmananik/alternative-drive
cd alternative-drive
make app                      # Python brain in .venv + AlternativeDrive.app
open app/build/AlternativeDrive.app
```

Or run `scripts/install.sh` directly (`--debug`, `--brain`, `--open`). The macOS app needs the Command Line Tools (`xcode-select --install`, Swift 6, no full Xcode). It starts its own brain. Onboarding asks for three permissions, lets you pick a model and paste its key (saved in your login Keychain), tells you plainly what it will send and to whom, then runs a **dry run** that clicks nothing. No key yet? Pick **Demo**.

## Try it

Dry run with the scripted demo model — no key, no network, nothing clicked:

```powershell
# Windows
.\.venv\Scripts\altdrive.exe run --provider fake:demo --decider local --text "show me a dry run"
```

```bash
# Linux / macOS
.venv/bin/altdrive run --provider fake:demo --decider local --text "show me a dry run"
```

Start the brain on loopback (`ws://127.0.0.1:8765/v1/session`), then connect the native client from a second terminal:

```powershell
# Windows — terminal 1
.\.venv\Scripts\altdrive.exe serve

# Windows — terminal 2
.\clients\target\release\altdrive-windows.exe --text "open Notepad and type hello"

# Connection check only (fake backends: nothing captured or touched)
.\clients\target\release\altdrive-windows.exe --fake --text "show me a dry run"
```

```bash
# Linux — terminal 1
.venv/bin/altdrive serve

# Linux — terminal 2
clients/target/release/altdrive-linux --text "open Files and go to Downloads"

# Connection check only (fake backends)
clients/target/release/altdrive-linux --fake --text "show me a dry run"
```

```bash
# macOS — terminal only, without the app (after make brain or install.sh --brain)
make demo                     # scripted dry run, no key needed
make doctor                   # what is missing and how to fix it, in plain words
make brain                    # the brain alone on ws://127.0.0.1:8765
```

## Four modes, from watching to driving

| Mode | What it does | Windows / Linux client | macOS app |
|---|---|---|---|
| **Dry-run** (default) | Plans every step on your real screen, prints what it would do and posts no input. | Default | Default |
| **Guide** | Explains, points and draws on screen; refuses every acting command itself. | `--mode guide` | Yes |
| **Background** | Acts inside the bound app through accessibility APIs (UIA, AT-SPI) while your pointer and keyboard stay yours. | `--mode background` | Default acting mode |
| **Drive** | Moves the real pointer and types the real keyboard. | `--mode drive --consent` | In-app consent in Settings |

**Esc twice stops everything** in every mode and releases any held key or button; touching the mouse or keyboard takes over (in background mode the client keeps acting in the bound app while you work elsewhere, and Esc twice still stops it). On Windows, Esc twice may not reach a normal process while an elevated window has focus: click a normal window first.

## Client options (Windows and Linux)

```text
altdrive-windows [--fake] [--brain URL] [--text TEXT]
                 [--mode dry-run|guide|background|drive] [--consent] [--approve]
                 [--private NAME|pid:N] [--seconds N]
```

| Flag | What it does |
|---|---|
| `--mode dry-run` | Default. Plans every step and posts nothing. |
| `--mode guide` | Explain and point; acting commands are refused. |
| `--mode background` | Acts inside the bound app via Windows UI Automation / Linux AT-SPI. Pointer and keyboard stay untouched. |
| `--mode drive --consent` | Posts real input (SendInput on Windows; XTest on X11, RemoteDesktop portal on Wayland). Refused unless you also pass `--consent` on that run. |
| `--private APP` | Binds the session to one running app instance (by executable name, pid plus creation time). Fails closed: no window means no frame, and other apps stay black. |
| `--approve` | Approves confirmations the brain asks for (send, delete, pay, passwords). Without it a headless client denies every confirmation. |
| `--brain URL`, `--text`, `--seconds N`, `--fake` | Brain address, the request to run (omit for a connection check), task time budget, and fake backends that capture and touch nothing. |

The brain's `run` command is also dry-run by default and takes `--live` to act; see `altdrive run --help`.

## Command line

`make app` (or `make brain-only` to skip the app) puts the `altdrive` command in `.venv`. On Windows and Linux, `scripts\install.ps1` / `scripts/install.sh` do the same. To install by hand instead:

```bash
python3 -m venv .venv
# Windows: .venv\Scripts\activate        Linux/macOS: source .venv/bin/activate
pip install -e ".[dev]"            # add ,voice for the microphone: ".[dev,voice]"
```

Check your setup — permissions, which API keys are visible (names only, never values), the selected model and what to fix in plain words:

```bash
altdrive doctor
```

Dry run on your real screen. It prints the commands and the OS events they would cause, and injects nothing:

```bash
export OPENROUTER_API_KEY=...       # and OPENAI_API_KEY for the decision model
altdrive run --dry-run --text "search for Jev in the browser" \
  --provider openrouter:anthropic/claude-haiku-5.5 --decider openai:gpt-6-luna
```

When the dry run looks right, go live. Alternative Drive asks you to confirm first. Press **Esc twice** within one second to stop everything; touching the mouse or keyboard pauses the agent.

```bash
altdrive run --live --text "search for Jev in the browser" \
  --provider openrouter:anthropic/claude-haiku-5.5 --decider openai:gpt-6-luna
```

Talk instead of typing:

```bash
altdrive run --voice --provider gemini:gemini-3.1-flash-lite           # microphone
altdrive run --voice-file hello.wav --provider gemini:gemini-3.1-flash-lite
altdrive run --voice-file hola.wav --stt whisper-local --stt-language es   # voice stays on this machine
altdrive replay runs/                                                  # timing table of the last run
```

## Voice that stays on your machine

`--stt whisper-local` (in the app: Settings > Voice > "Voice stays on this machine") turns speech into text on a Whisper server on this machine. Alternative Drive sends the audio only to a literal loopback address (127.0.0.1 or ::1), never follows a redirect, ignores proxy settings for this call and sends no key. Live mode is refused while it is on, because Live streams the microphone to its model. The text of your request still goes to the model you picked. No model is bundled; install the server once (tested with whisper.cpp v1.9.5, commit `d1be6fde11ac6e0407606b4e42fe72d34add8037`).

On-device speech models (`parakeet:v3`, `canary:180m-flash`, `whisper:small`, `whisper:turbo`) run through ONNX Runtime, part of the `local-stt` extra when your Python is 3.12 or 3.13; `scripts/install.sh` and `scripts\install.ps1` install it automatically when wheels exist for your platform. From the command line: `altdrive speech-model install parakeet:v3`, then `altdrive serve --stt parakeet:v3`. Remove one with `altdrive speech-model remove <model>`.

## Use it from other agents (MCP)

`altdrive mcp` serves MCP over stdio. For HTTP, set `ALTDRIVE_MCP_TOKEN` to a random secret generated with `openssl rand -hex 32`, start `altdrive mcp --http 127.0.0.1:8766`, and send `Authorization: Bearer <token>` on every request to `http://127.0.0.1:8766/mcp`. Put your provider keys in the environment the server starts in. If a client cannot find `altdrive`, use the full path from `command -v altdrive` (on Windows: `(Get-Command altdrive).Source`).

Claude Code:

```bash
claude mcp add altdrive -- altdrive mcp
```

Codex (`~/.codex/config.toml`):

```toml
[mcp_servers.altdrive]
command = "altdrive"
args = ["mcp"]
```

Cursor (`.cursor/mcp.json`):

```json
{ "mcpServers": { "altdrive": { "command": "altdrive", "args": ["mcp"] } } }
```

Tools: `altdrive_observe`, `altdrive_run_task`, `altdrive_task_status`, `altdrive_tasks`, `altdrive_act`, `altdrive_decide`, `altdrive_point`, `altdrive_stop`, `altdrive_set_mode`. `altdrive act` validates and passes command lines through the same safety gate. Run `altdrive serve` with a client connected and the MCP server drives it through the same brain. With no client connected, it captures the screen itself and runs in dry-run only.

## Use any model

| Provider string | Uses |
|---|---|
| `openai:<model>` | OpenAI Responses API, streamed |
| `openai-realtime:<model>` | OpenAI Realtime over WebSocket |
| `anthropic:<model>` | Anthropic Messages API, streamed |
| `gemini:<model>` | Google Gemini, streamed |
| `gemini-live:<model>` | Gemini Live API (audio and frames in) |
| `gemini-computer-use:<model>` | Gemini Computer Use, actions converted to commands |
| `openrouter:<model id>` | any model on OpenRouter, e.g. `openrouter:anthropic/claude-haiku-5.5` |
| `deepseek:<model>` | DeepSeek Chat Completions, streamed with thinking off, e.g. `deepseek:deepseek-flash` (`deepseek-v4-pro` cannot read images) |
| `ollama:<model>`, `lmstudio:<model>`, `vllm:<model>`, `openai-compatible:<model>` | local or self-hosted servers |
| `chatgpt:` or `chatgpt:<model>` | your ChatGPT plan, no API key: runs the Codex CLI you installed and signed in with (`codex login`), locked down to one tool that returns command lines |
| `opencode:` or `opencode:<model>` | the OpenCode app/service already running and signed in on this computer, no API key: uses its local API (`127.0.0.1`) and its free vision models, with screenshots sent through OpenCode |

Decision models (`--decider`): `openai:gpt-6-luna` (OpenAI Decisions API), `structured:<provider string>` (JSON answers from any provider above), `jev` (TypeSafe), `jev:openrouter:typesafe/jev-1.14` (Jev through OpenRouter), `local` (offline heuristics, used when no key is set).

Keys are read from environment variables (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY`, `DEEPSEEK_API_KEY`, ...) at call time and never written to disk. Use another variable name with `--key-env anthropic=MY_CLAUDE_KEY`. See `.env.example`.

Full provider, speech and pointer-lane details are in the [docs site](https://ashiqurrahmananik.github.io/alternative-drive/).

## Features

- **Any model, no lock-in.** One `vendor:model` string picks the planner; OpenAI, Anthropic, Gemini, OpenRouter, DeepSeek, Ollama, LM Studio, vLLM or any OpenAI-compatible server.
- **Safe by default.** Dry-run unless you choose otherwise; drive mode needs explicit `--consent` in the headless clients and in-app consent on macOS. Confirmations for sending, deleting, paying and passwords are enforced in code, not left to the model.
- **Private mode.** Capture and accessibility read only the one app you pick; everything else is black and unread. Password fields are never read.
- **Native backends on every OS.** Windows.Graphics.Capture + UI Automation + background input on Windows; X11 Composite and Wayland portals with AT-SPI and PipeWire on Linux; ScreenCaptureKit, Accessibility and CGEvent on macOS.
- **Instant commands, no model.** "Scroll down", "next tab", "zoom in", "press ctrl+t", "click", "type hello" run in about a millisecond with no model call.
- **Streaming planner.** Each command line runs the moment the model finishes writing it, so you see progress while it thinks.
- **MCP server.** Other agents such as Claude Code, Codex or Cursor can watch the screen, start tasks and send commands through the same safety gate.
- **No telemetry.** Runs are recorded to local JSONL only; `altdrive replay` prints the timing table for any run.

## Build and test

```bash
# Python brain (all OSes)
.venv/bin/python -m pytest          # Windows: .venv\Scripts\python.exe -m pytest

# Rust clients (Windows and Linux)
cargo test --locked --manifest-path clients/Cargo.toml -p altdrive-client-core
cargo test --locked --manifest-path clients/Cargo.toml -p altdrive-windows
cargo test --locked --manifest-path clients/Cargo.toml -p altdrive-linux
cargo build --locked --release --manifest-path clients/Cargo.toml -p altdrive-windows   # on Windows
cargo build --locked --release --manifest-path clients/Cargo.toml -p altdrive-linux     # on Linux

# macOS app and full suites (see Makefile)
make test-macos
make test-all
```

Linux end-to-end tests against real backends run under Xvfb with at-spi2-core and a GTK fixture: `clients/linux/scripts/e2e.sh`. Windows-specific end-to-end tests are gated on the Windows CI runner.

## Project layout

```text
src/altdrive/         Python brain: planner, safety gate, capture, providers, MCP, server
clients/              Rust workspace: core protocol/session + altdrive-windows + altdrive-linux
  core/               shared session, protocol, safety gate, runner (CLI args)
  windows/            Windows backends and altdrive-windows binary
  linux/              Linux backends and altdrive-linux binary
app/                  macOS SwiftUI menu-bar app (AlternativeDrive.app)
protocol/             JSON Schema for the v1 brain <-> client protocol
scripts/              install.sh (macOS/Linux) and install.ps1 (Windows)
docs/                 GitHub Pages site (served from main:/docs)
tests/                Python tests
```

## What leaves your computer

While Alternative Drive runs, it streams your screen to the model you pick, like other screen agents. The first time, it tells you before any frame is sent. In Private mode only the app you pick is captured and read; password fields are never read.

| Who gets it | What | How often |
|---|---|---|
| Your model (OpenRouter, OpenAI, Anthropic, Google, DeepSeek, OpenCode, ...) | Newest frame, task, accessibility text, your notes for the app in use | Once per planning turn |
| Live model (Google by default, or OpenAI) | Voice and screen | While Live is on |
| Local model (Ollama, LM Studio, vLLM, `openai-compatible`) | Nothing leaves your machine | — |

Your API keys stay on your machine (login Keychain on macOS, environment variables or OS keyring elsewhere). Run logs and replays stay in local JSONL files under `runs/`. There is no telemetry and no phone-home. Full details: [What leaves your computer](https://ashiqurrahmananik.github.io/alternative-drive/privacy/).

## Safety

- **Dry-run by default everywhere.** The CLI stays dry-run unless you pass `--live` and confirm. The Windows and Linux clients stay dry-run unless you choose another mode; drive needs `--consent`. The macOS app acts in Background mode by default; Drive needs in-app consent.
- **Asks before what you cannot undo.** Sending a message or email, deleting, purchases and payments, and entering credentials ask first. Headless clients deny these unless you pass `--approve`. On macOS, Settings > Safety can turn confirmations off.
- **Esc twice stops everything.** Press it twice within one second; held keys are released.
- **Your input wins.** Moving the mouse or typing takes over from the agent in drive and dry-run modes.
- **Passwords stay out.** Password and secure field values are never read or sent.
- **MCP stays local.** HTTP binds to `127.0.0.1` and requires a bearer token.

Report vulnerabilities privately; see [SECURITY.md](SECURITY.md).

## FAQ

**Do I need an API key?** Not to try it: the Demo model (`--provider fake:demo`) is scripted and runs offline, and a local model through Ollama needs no key. If OpenCode is already signed in on your computer, `--provider opencode:<model>` (or just `--provider opencode:`) uses its local service with no API key too. For real work with other clouds, one OpenRouter key gives you most models; OpenAI, Anthropic and Gemini keys work directly.

**Where do my keys go?** On macOS the app keeps them in your login Keychain and passes the ones the brain needs to the brain it starts. A brain you start yourself, and the command line, read your environment instead. Keys are never written to files or logs, and provider errors that echo a key back are scrubbed before they are shown or logged.

**Will it take over my mouse?** Only in Drive mode, which you have to opt into (`--consent` on Windows/Linux, in-app consent on macOS). Dry-run posts nothing, and Background acts inside your apps while your pointer stays put. Esc twice stops everything in every mode.

**Windows or Linux — what is missing?** The Python brain and the native Windows and Linux Rust clients are built and tested in CI on all three operating systems; the clients cover dry-run, guide, background, private mode and consented drive. The macOS app is the most polished front end today. Packaged installers for Windows/Linux are built by scripts but are not yet published as signed downloads, so install from source. Expect rough edges on real desktops and please report what you find.

**Do I need Xcode on macOS?** No. The Command Line Tools build and test everything.

**The app says it cannot find its brain.** Run `make app` in the Alternative Drive folder (it records where the brain lives), then click Retry. `make doctor` explains anything else that is missing.

## Contributing

Issues and pull requests are welcome. Please run the Python tests and, if you touched `clients/`, the Rust tests before opening a PR. Keep changes consistent with the existing structure and style.

## Support

If Alternative Drive saves you time, you can support development:

<a href="https://buymeacoffee.com/ashiquranik"><img src="https://img.shields.io/badge/Buy%20Me%20a%20Coffee-ashiquranik-FFDD00?style=for-the-badge&logo=buymeacoffee&logoColor=black" alt="Buy Me a Coffee"></a>

[**☕ Buy Me a Coffee →**](https://buymeacoffee.com/ashiquranik)

## License

MIT. See [LICENSE](LICENSE).

Alternative Drive is a cross-platform fork of [Freefall](https://github.com/walidboulanouar/freefall) by Walid Boulanouar, also MIT licensed. It is not affiliated with OpenAI. Provider names and model names are trademarks of their respective owners.
