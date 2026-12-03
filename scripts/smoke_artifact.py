"""Smoke-test an unpacked RobloxForge release artifact.

The release workflow used to run `python tests/run_tests.py || echo "tests not shipped"` inside the
archive - a check that could not fail, because tests/ is deliberately not shipped. This script
tests what a downloader actually gets: the package imports, the CLI starts, an offline command
produces real output, the skill catalog is present, and the MCP server answers `initialize` and
`tools/list`. Any failure exits non-zero so the release stops.
"""
import json
import os
import subprocess
import sys
import threading

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLI = os.path.join(ROOT, "src", "rbforge_cli.py")
SERVER = os.path.join(ROOT, "mcp_server", "server.py")
EXPECTED_TOOLS = ("rb_check", "rb_verify_receipt", "rb_studio_push", "rb_traps_review", "rb_audit")


def fail(message):
    print("SMOKE FAIL: %s" % message)
    sys.exit(1)


def run(argv):
    return subprocess.run([sys.executable] + argv, capture_output=True, text=True)


def main():
    sys.path.insert(0, os.path.join(ROOT, "src"))
    import rbforge

    print("import rbforge %s" % rbforge.__version__)

    out = run([CLI, "--help"])
    if out.returncode != 0 or "check" not in out.stdout:
        fail("CLI --help rc=%s %s" % (out.returncode, (out.stderr or out.stdout)[:300]))
    print("cli --help ok")

    out = run([CLI, "probe"])
    if out.returncode != 0 or "console" not in out.stdout:
        fail("rbforge probe rc=%s %s" % (out.returncode, (out.stderr or out.stdout)[:300]))
    print("probe list ok")

    # The whole shipped catalog, not the two skills this check used to know about.
    sys.path.insert(0, os.path.join(ROOT, "src"))
    from rbforge import skills as skill_mod

    on_disk = sorted(n for n in os.listdir(os.path.join(ROOT, "skills"))
                     if os.path.isdir(os.path.join(ROOT, "skills", n)))
    missing = [n for n in skill_mod.OUR_SKILLS if n not in on_disk]
    unexpected = [n for n in on_disk if n not in skill_mod.OUR_SKILLS]
    if missing or unexpected:
        fail("skill catalog mismatch: missing=%s unexpected=%s" % (missing, unexpected))
    for name in skill_mod.OUR_SKILLS:
        path = os.path.join(ROOT, "skills", name, "SKILL.md")
        if not os.path.isfile(path) or os.path.getsize(path) < 40:
            fail("skill %s has no usable SKILL.md" % name)
        text = open(path, encoding="utf-8").read()
        if not text.startswith("---") or "description:" not in text:
            fail("skill %s has no frontmatter description" % name)
    print("skills present: %d" % len(skill_mod.OUR_SKILLS))

    proc = subprocess.Popen([sys.executable, SERVER], stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, text=True)
    assert proc.stdin is not None and proc.stdout is not None
    try:
        def rpc(message, timeout=30.0):
            # A blocked readline would hang the release workflow forever; bound every answer.
            result = {}

            def read():
                try:
                    result["line"] = proc.stdout.readline()
                except Exception as exc:  # noqa: BLE001 - reported below
                    result["error"] = exc

            thread = threading.Thread(target=read, daemon=True)
            thread.start()
            proc.stdin.write(json.dumps(message) + "\n")
            proc.stdin.flush()
            thread.join(timeout)
            if thread.is_alive():
                fail("MCP server did not answer within %.0fs" % timeout)
            if "error" in result:
                fail("MCP read failed: %s" % result["error"])
            line = result.get("line") or ""
            if not line:
                fail("MCP server closed the pipe")
            return json.loads(line)

        init = rpc({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                    "params": {"protocolVersion": "2024-11-05", "capabilities": {},
                               "clientInfo": {"name": "smoke", "version": "1"}}})
        if "result" not in init:
            fail("initialize returned %s" % json.dumps(init)[:300])
        listed = rpc({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        tools = (listed.get("result") or {}).get("tools") or []
        names = {t.get("name") for t in tools}
        missing = [n for n in EXPECTED_TOOLS if n not in names]
        if missing:
            fail("tools/list missing %s (got %d tools)" % (missing, len(names)))
        print("mcp handshake ok: %d tools" % len(names))
    finally:
        proc.kill()

    print("SMOKE OK")


if __name__ == "__main__":
    main()
