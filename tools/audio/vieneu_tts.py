"""VieNeu-TTS local Vietnamese text-to-speech provider tool."""

from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path
from typing import Any

from tools.base_tool import (
    BaseTool,
    Determinism,
    ExecutionMode,
    ResourceProfile,
    RetryPolicy,
    ToolResult,
    ToolRuntime,
    ToolStability,
    ToolStatus,
    ToolTier,
)


# VieNeu runs in an isolated Python environment because its ONNX stack is not
# compatible with the project's current Python 3.14 runtime.
class VieNeuTTS(BaseTool):
    name = "vieneu_tts"
    version = "0.1.0"
    tier = ToolTier.VOICE
    capability = "tts"
    provider = "vieneu"
    stability = ToolStability.BETA
    execution_mode = ExecutionMode.SYNC
    determinism = Determinism.STOCHASTIC
    runtime = ToolRuntime.LOCAL

    # VieNeu v3 Turbo ships sea-g2p, so the CPU runtime needs only its isolated Python SDK.
    dependencies = ["python:.venv-vieneu/Scripts/python.exe"]
    install_instructions = (
        "Run the documented Windows setup in docs/VIENEU_TTS_SETUP.md. "
        "It installs eSpeak NG and creates .venv-vieneu with the local vieneu SDK."
    )
    agent_skills = ["text-to-speech"]

    capabilities = ["text_to_speech", "offline_generation", "voice_selection", "style_control"]
    supports = {
        "voice_cloning": False,
        "multilingual": True,
        "offline": True,
        "native_audio": True,
        "styles": True,
    }
    best_for = [
        "high-quality local Vietnamese narration",
        "Vietnamese and English code-switching",
        "built-in Vietnamese voices with natural, news, or storytelling delivery",
    ]
    not_good_for = [
        "voice cloning on a CPU-only installation",
        "first-run use without an Internet connection while models download",
    ]

    input_schema = {
        "type": "object",
        "required": ["text"],
        "properties": {
            "text": {"type": "string"},
            "voice": {
                "type": "string",
                "default": "Phạm Tuyên",
                "description": "VieNeu preset voice name. Use list_voices() to inspect installed names.",
            },
            # Accept the selector's standard field so a named VieNeu voice survives routing.
            "voice_id": {
                "type": "string",
                "description": "Alias for the VieNeu preset voice name when called through tts_selector.",
            },
            "style": {
                "type": "string",
                "enum": ["tu_nhien", "tin_tuc", "doc_truyen"],
                "default": "tu_nhien",
            },
            "precision": {
                "type": "string",
                "enum": ["int8", "fp32"],
                "default": "int8",
                "description": "CPU ONNX precision. int8 is faster; fp32 prioritizes fidelity.",
            },
            "output_path": {"type": "string"},
        },
    }

    resource_profile = ResourceProfile(
        cpu_cores=4, ram_mb=4096, vram_mb=0, disk_mb=3000, network_required=False
    )
    retry_policy = RetryPolicy(max_retries=0, retryable_errors=[])
    idempotency_key_fields = ["text", "voice", "style", "precision"]
    side_effects = ["writes a 48 kHz WAV file to output_path", "downloads local models on first use"]
    user_visible_verification = ["Listen to a short sample for voice and pacing before batch narration"]

    @staticmethod
    def _python_path() -> Path:
        configured = os.getenv("VIENEU_PYTHON")
        if configured:
            return Path(configured)
        return Path(".venv-vieneu") / "Scripts" / "python.exe"

    def get_status(self) -> ToolStatus:
        python_path = self._python_path()
        if not python_path.is_file():
            return ToolStatus.UNAVAILABLE
        check = subprocess.run(
            [str(python_path), "-c", "import vieneu"],
            capture_output=True,
            timeout=15,
        )
        return ToolStatus.AVAILABLE if check.returncode == 0 else ToolStatus.UNAVAILABLE

    def estimate_cost(self, inputs: dict[str, Any]) -> float:
        return 0.0

    def execute(self, inputs: dict[str, Any]) -> ToolResult:
        if self.get_status() != ToolStatus.AVAILABLE:
            return ToolResult(success=False, error="VieNeu-TTS is not available. " + self.install_instructions)

        output_path = Path(inputs.get("output_path", "tts_output.wav"))
        output_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "text": inputs["text"],
            # Prefer the direct provider field, then accept the selector's voice_id alias.
            "voice": inputs.get("voice") or inputs.get("voice_id", "Phạm Tuyên"),
            "style": inputs.get("style", "tu_nhien"),
            "precision": inputs.get("precision", "int8"),
            "output_path": str(output_path),
        }
        runner = (
            "import json, sys\n"
            "from vieneu import Vieneu\n"
            "request = json.loads(sys.stdin.read())\n"
            "with Vieneu(backend='onnx', precision=request['precision']) as tts:\n"
            "    audio = tts.infer(request['text'], voice=request['voice'], style=request['style'])\n"
            "    tts.save(audio, request['output_path'])\n"
        )
        start = time.time()
        try:
            proc = subprocess.run(
                [str(self._python_path()), "-c", runner],
                input=json.dumps(payload, ensure_ascii=False),
                capture_output=True,
                text=True,
                encoding="utf-8",
                env={**os.environ, "PYTHONUTF8": "1"},
                timeout=1800,
            )
        except subprocess.TimeoutExpired:
            return ToolResult(success=False, error="VieNeu-TTS timed out after 30 minutes.")

        if proc.returncode != 0:
            return ToolResult(success=False, error=f"VieNeu-TTS failed (exit {proc.returncode}): {proc.stderr.strip()}")
        if not output_path.is_file():
            return ToolResult(success=False, error=f"VieNeu-TTS output file missing: {output_path}")

        return ToolResult(
            success=True,
            data={
                "provider": self.provider,
                "voice": payload["voice"],
                "style": payload["style"],
                "precision": payload["precision"],
                "text_length": len(payload["text"]),
                "output": str(output_path),
                "format": "wav",
                "sample_rate_hz": 48000,
            },
            artifacts=[str(output_path)],
            model="VieNeu-TTS-v3-Turbo",
            duration_seconds=round(time.time() - start, 2),
        )

    # This helper exposes preset voices without turning a model load into a render.
    def list_voices(self) -> ToolResult:
        if self.get_status() != ToolStatus.AVAILABLE:
            return ToolResult(success=False, error="VieNeu-TTS is not available. " + self.install_instructions)
        runner = "from vieneu import Vieneu\nimport json\nwith Vieneu(backend='onnx') as tts: print(json.dumps(tts.list_preset_voices(), ensure_ascii=False))\n"
        proc = subprocess.run(
            [str(self._python_path()), "-c", runner],
            capture_output=True,
            text=True,
            encoding="utf-8",
            env={**os.environ, "PYTHONUTF8": "1"},
            timeout=600,
        )
        if proc.returncode != 0:
            return ToolResult(success=False, error=f"VieNeu-TTS voice listing failed: {proc.stderr.strip()}")
        return ToolResult(success=True, data={"provider": self.provider, "voices": json.loads(proc.stdout)})
