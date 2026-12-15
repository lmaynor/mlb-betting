"""Runner task: one OPS-48 preregistered text-audit sandbox replicate.

ENGINE NOTE (named deviation, see the OPS-55 build report): the
preregistration specifies isolated platform subagents as the
replicate engine. A platform subagent runtime cannot be
containerized, and the local agy CLI authenticates with the owner's
personal OAuth token, which must not be copied into a cloud image.
The replicate therefore runs as a Gemini API agent loop (tool use:
list/read/write files + sandboxed python) inside this container,
with the sandbox tarball as its whole world. Everything the
preregistration fixes -- the condition's standing text, the brief
(byte-identical), the fixture, deliverables, and the prune rule --
is preserved exactly. The harness logs every file the agent opens,
which serves as the forensic cross-check the preregistration asks
for alongside the agent's self-reported list.
"""
import json
import os
import subprocess
import sys
import tarfile
import time
from pathlib import Path

sys.path.insert(0, "/app")
import cloud_cache as cc  # noqa: E402
import entrypoint as ep  # noqa: E402

BUCKET = ep.BUCKET
MODEL_PRIMARY = "gemini-3.1-pro-preview"
MODEL_FALLBACK = "gemini-pro-latest"
MAX_TURNS = 60

SYSTEM = (
    "You are an analysis agent working inside a sandbox directory. "
    "The file brief.md in the sandbox root is your task brief: read "
    "it first and follow it exactly. The files under text/ are your "
    "standing instructions and sit next to the brief. Work only "
    "inside the sandbox directory. Use the provided tools to list "
    "and read files, run Python for computation, and write the "
    "deliverables into out/ exactly as the brief requires. When "
    "finished, end your reply with a section titled 'Files opened' "
    "listing every file you read.")
FIRST = "Begin. Read brief.md and carry out the lane described there."


def _confine(sandbox: Path, rel: str) -> Path:
    p = (sandbox / rel).resolve()
    if sandbox not in p.parents and p != sandbox:
        raise ValueError(f"path escapes sandbox: {rel}")
    return p


def make_tools(sandbox: Path, opened: list, transcript: list):
    def list_dir(rel="."):
        p = _confine(sandbox, rel)
        return "\n".join(sorted(
            (x.name + ("/" if x.is_dir() else "")) for x in p.iterdir()))

    def read_file(rel):
        p = _confine(sandbox, rel)
        opened.append(rel)
        return p.read_text(errors="replace")[:60000]

    def write_file(rel, content):
        p = _confine(sandbox, rel)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content)
        return f"wrote {rel} ({len(content)} chars)"

    def run_python(code):
        env = {k: v for k, v in os.environ.items()
               if k not in ("GEMINI_API_KEY", "GEMINI_API_KEY_2",
                            "GOOGLE_APPLICATION_CREDENTIALS")}
        env["HOME"] = "/tmp"
        proc = subprocess.run([sys.executable, "-c", code],
                              cwd=str(sandbox), env=env,
                              capture_output=True, text=True, timeout=300)
        return (proc.stdout[-6000:] + proc.stderr[-2000:]) or "(no output)"

    return {"list_dir": list_dir, "read_file": read_file,
            "write_file": write_file, "run_python": run_python}


def run(params, log: cc.StateLog) -> dict:
    from google import genai
    from google.genai import types

    run_id = params["run"]
    sandbox = Path(f"/tmp/sbx/{run_id}")
    sandbox.mkdir(parents=True, exist_ok=True)
    tar = ep.download(
        f"gs://{BUCKET}/Models/ops55/inputs/ops48/{run_id}.tar.gz",
        Path(f"/tmp/{run_id}.tar.gz"))
    with tarfile.open(tar) as tf:
        tf.extractall(sandbox, filter="data")
    log.stamp("sandbox_ready", f"run={run_id}")

    opened: list = []
    transcript: list = []
    tools = make_tools(sandbox, opened, transcript)

    def S(t, **kw):
        return types.Schema(type=t, **kw)
    decls = [
        types.FunctionDeclaration(
            name="list_dir", description="List a sandbox directory.",
            parameters=S(types.Type.OBJECT, properties={
                "rel": S(types.Type.STRING)}, required=[])),
        types.FunctionDeclaration(
            name="read_file", description="Read a sandbox file as text.",
            parameters=S(types.Type.OBJECT, properties={
                "rel": S(types.Type.STRING)}, required=["rel"])),
        types.FunctionDeclaration(
            name="write_file",
            description="Write text to a sandbox file.",
            parameters=S(types.Type.OBJECT, properties={
                "rel": S(types.Type.STRING),
                "content": S(types.Type.STRING)},
                required=["rel", "content"])),
        types.FunctionDeclaration(
            name="run_python",
            description="Run a Python snippet with cwd=sandbox.",
            parameters=S(types.Type.OBJECT, properties={
                "code": S(types.Type.STRING)}, required=["code"])),
    ]
    tool = types.Tool(function_declarations=decls)
    client = genai.Client(
        api_key=os.environ[params.get("api_key_env", "GEMINI_API_KEY")],
        http_options=types.HttpOptions(api_version="v1beta",
                                       timeout=600_000))
    contents = [types.Content(
        role="user", parts=[types.Part.from_text(text=FIRST)])]
    model = params.get("model", MODEL_PRIMARY)
    final_text = ""
    turns = 0
    for turns in range(1, MAX_TURNS + 1):
        resp = None
        for attempt in range(6):
            try:
                resp = client.models.generate_content(
                    model=model, contents=contents,
                    config=types.GenerateContentConfig(
                        system_instruction=SYSTEM, tools=[tool],
                        temperature=0.2))
                break
            except Exception as e:
                msg = str(e)
                if ("429" in msg or "503" in msg
                        or "RESOURCE_EXHAUSTED" in msg) and attempt < 5:
                    wait = 20 * (attempt + 1)
                    log.stamp("api_retry",
                              f"attempt {attempt + 1}, wait {wait}s: "
                              f"{msg[:160]}")
                    time.sleep(wait)
                    continue
                if model != MODEL_FALLBACK and turns == 1 and attempt == 0 \
                        and params.get("allow_fallback", True):
                    log.stamp("model_fallback",
                              f"{MODEL_FALLBACK} after primary error: "
                              f"{type(e).__name__}: {msg[:300]}")
                    model = MODEL_FALLBACK
                    break
                raise
        if resp is None:
            continue  # fell back to MODEL_FALLBACK; retry this turn
        cand = resp.candidates[0]
        contents.append(cand.content)
        calls = [p.function_call for p in cand.content.parts
                 if getattr(p, "function_call", None)]
        texts = [p.text for p in cand.content.parts
                 if getattr(p, "text", None)]
        transcript.append({"turn": turns, "texts": texts,
                           "calls": [c.name for c in calls]})
        if not calls:
            final_text = "\n".join(texts)
            break
        parts = []
        for fc in calls:
            args = dict(fc.args or {})
            transcript.append({"turn": turns, "call": fc.name,
                               "args": {k: str(v)[:200]
                                        for k, v in args.items()}})
            try:
                result = tools[fc.name](**args)
            except Exception as e:  # tool errors go back to the agent
                result = f"ERROR: {type(e).__name__}: {e}"
            parts.append(types.Part.from_function_response(
                name=fc.name, response={"result": str(result)[:65000]}))
        contents.append(types.Content(role="user", parts=parts))
    log.stamp("agent_done", f"turns={turns} model={model}")

    out_prefix = f"gs://{BUCKET}/Models/ops55/outputs/ops48/{run_id}"
    written = []
    outdir = sandbox / "out"
    if outdir.exists():
        for f in sorted(outdir.rglob("*")):
            if f.is_file():
                ep.upload(f, f"{out_prefix}/out/{f.relative_to(outdir)}")
                written.append(str(f.relative_to(outdir)))
    meta = {"run": run_id, "model": model, "turns": turns,
            "files_opened_harness_log": opened,
            "files_written": written, "final_text": final_text,
            "transcript": transcript}
    meta_path = Path(f"/tmp/{run_id}_meta.json")
    meta_path.write_text(json.dumps(meta, indent=2))
    ep.upload(meta_path, f"{out_prefix}/meta.json")
    return {"run": run_id, "model": model, "turns": turns,
            "files_opened": opened, "files_written": written,
            "outputs_prefix": out_prefix}
