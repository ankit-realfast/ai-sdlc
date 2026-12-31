"""A stdio MCP server that exposes deployment as three allowlisted tools."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sdlc import deploy  # noqa: E402
from sdlc.repo import Repo  # noqa: E402

DESCRIPTIONS = {
    "deploy": "Deploy a version to an environment. Production needs a merged release authorization.",
    "status": "Show what is running in an environment and whether it is healthy.",
    "rollback": "Return an environment to its previous version.",
}


def tools(repo):
    env = {"type": "string", "enum": list(repo.config["environments"])}
    for name, text in DESCRIPTIONS.items():
        schema = {"type": "object", "properties": {"environment": env}, "required": ["environment"]}
        if name == "deploy":
            schema["properties"]["version"] = {"type": "string"}
            schema["required"] = ["environment", "version"]
        yield {"name": name, "description": text, "inputSchema": schema}


def handle(repo, method, params):
    if method == "initialize":
        return {"protocolVersion": params.get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}},
                "serverInfo": {"name": "deploy", "version": "1.0.0"}}
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": list(tools(repo))}
    if method == "tools/call" and params.get("name") in DESCRIPTIONS:
        args = params.get("arguments", {})
        ok, output = deploy.run(repo, params["name"], args.get("environment", ""), args.get("version", ""))
        return {"content": [{"type": "text", "text": output or "done"}], "isError": not ok}
    raise ValueError(f"unsupported: {method}")


def serve():
    for line in sys.stdin:
        if not line.strip():
            continue
        request = json.loads(line)
        if "id" not in request:  # notification
            continue
        reply = {"jsonrpc": "2.0", "id": request["id"]}
        try:
            # A fresh Repo each time: approvals and config can change while the server runs.
            reply["result"] = handle(Repo(), request["method"], request.get("params") or {})
        except Exception as error:
            reply["error"] = {"code": -32603, "message": str(error)}
        print(json.dumps(reply), flush=True)


if __name__ == "__main__":
    serve()
