import os
import subprocess
import json
import argparse
from groq import Groq

CONTAINER_NAME = "agent-sandbox"
IMAGE_NAME     = "agent-image"
WORKSPACE      = os.path.abspath(os.environ.get("AGENT_PROJECT", os.getcwd())) # current directory if not specified

"""
    Minimal container image just python for now
"""
DOCKERFILE = """\
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends \\
    git curl wget ripgrep vim bash && \\
    rm -rf /var/lib/apt/lists/*
RUN pip install requests numpy pandas matplotlib
WORKDIR /workspace
"""

"""
    Make it as minimal as possible because 
    it is going to be appended with each request
"""
SYSTEM_PROMPT = """You are a coding agent running inside a container.
Your workspace is /workspace — that is the only directory you can write to.

You have one tool: bash. Use it for everything: reading files, writing files,
running tests, installing packages, whatever you need.

You MUST call the bash tool using the proper JSON function-calling format.

When you are finished, reply in plain text with no tool call.
"""

""" 
    from https://console.groq.com/docs/tool-use/overview
    How Tool Use Works
    There are a few important pieces in the tool calling process:
        - A request is made to the model with tool definitions
        - The model returns tool call requests
        - The tool is executed and results are returned to the model
        - The model evaluates the results and continues or completes
"""

""" 
    To use tools, the model must be provided with tool definitions. 
    These tool definitions are in JSON schema format and are passed to 
    the model via the tools parameter in the API request.
"""
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "bash",
            "description": "Run a shell command inside the sandbox container. Cwd is /workspace.",
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {"type": "string"}
                },
                "required": ["command"],
            },
        },
    }
]

class ToolCall:
    def __init__(self, id, name, arguments):
        self.id = id
        self.name = name
        self.arguments = arguments

class LLMResponse:
    def __init__(self, content, tool_calls):
        self.content = content
        self.tool_calls = tool_calls

""" 
    abstract the model
"""
class LLMProvider:
    def chat(self, messages: list, tools: list, retries: int = 3) -> "LLMResponse":
        raise NotImplementedError(f"{type(self).__name__} must implement chat()")

""" 
    The only free option I could find
    add the api key to your enviroment vars
"""
class GroqProvider(LLMProvider):
    def __init__(self):
        self.client = Groq(api_key=os.environ["GROQ_API_KEY"])
        self.model = "moonshotai/kimi-k2-instruct-0905"
        # self.model = "llama-3.3-70b-versatile"

    def chat(self, messages, tools, retries=3):
        for attempt in range(retries):
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    tools=tools,
                    tool_choice="auto", # The model can pick between generating a message or calling one or more tools.
                )
                """ 
                    A list of chat completion choices.
                    the way I understand it is the model can reply with two choices to choose from
                    I just take the first one
                """
                msg = response.choices[0].message
                """ 
                    When the model decides to use a tool, 
                    it returns structured tool calls in the response 
                """
                tool_calls = []
                if msg.tool_calls:
                    for c in msg.tool_calls:
                        tool_calls.append(ToolCall(
                            id=c.id,
                            name=c.function.name,
                            arguments=json.loads(c.function.arguments),
                        ))
                return LLMResponse(content=msg.content, tool_calls=tool_calls)
            except Exception as e:
                if attempt == retries - 1:
                    raise
                print(f"[agent] LLM call failed (attempt {attempt+1}/{retries}): {e}")

""" 
    checks if the container is already up
    podman inspect --format {{.State.Running}}
"""
def container_running():
    result = subprocess.run(
        ["podman", "inspect", "--format", "{{.State.Running}}", CONTAINER_NAME],
        capture_output=True, text=True,
    )
    return result.returncode == 0 and result.stdout.strip() == "true"

""" 
    Create the image
"""
def cmd_build():
    df_path = "/tmp/agent.Dockerfile"
    with open(df_path, "w") as f:
        f.write(DOCKERFILE)
    print(f"[agent] Building image {IMAGE_NAME}...")
    subprocess.run(
        ["podman", "build", "-f", df_path, "-t", IMAGE_NAME, "."],
        check=True,
    )
    print("[agent] Image built.")

def cmd_create():
    if container_running():
        print("[agent] Container already running. Kill it first with: agent kill")
        return

    subprocess.run(["podman", "rm", "-f", CONTAINER_NAME], capture_output=True)

    cmd_build()

    print(f"[agent] Creating container {CONTAINER_NAME}...")
    print(f"[agent] Project directory: {WORKSPACE}")
    subprocess.run([
        "podman", "run", "-d",
        "--name", CONTAINER_NAME,
        "--network", "none",           # no internet by default
        "--memory", "512m",            # cap memory
        "--cpus", "1.0",
        "--cap-drop", "ALL",
        "--security-opt", "label=disable",
        # "--security-opt", "no-new-privileges=true",
        "--userns", "keep-id",
        "-v", f"{WORKSPACE}:/workspace:z",  # project dir is the ONLY mount
        "-w", "/workspace",
        IMAGE_NAME,
        "sleep", "infinity",
    ], check=True)
    print("[agent] Container ready.")

def cmd_attach():
    if not container_running():
        print("[agent] Container not running. Start it with: agent create")
        return
    os.execvp("podman", ["podman", "exec", "-it", CONTAINER_NAME, "bash"])

def cmd_kill():
    subprocess.run(["podman", "rm", "-f", CONTAINER_NAME], check=True)
    print("[agent] Container killed.")

def run_in_sandbox(command: str, timeout_secs: int = 30) -> str:
    print(f"\n[TOOL] $ {command}")
    """ 
        wrap the command in a "scope" (a tracked process group) 
        and apply resource limits to that group via cgroups 
        Wrapping in a systemd scope ensures the limits apply to the entire tree (child processes also).
    """    
    full_command = [
        "systemd-run",
        "--user",
        "--scope",
        "--quiet",
        "--property=MemoryMax=256M",
        "--property=CPUQuota=50%",
        "--",
        "timeout", str(timeout_secs),       # kill anythin that runs for long
        "podman", "exec",
        CONTAINER_NAME,
        "bash", "-lc", command,
    ]

    try:
        result = subprocess.run(
            full_command,
            capture_output=True,
            text=True,
            timeout=timeout_secs + 5,  # outer safety net
        )
        output = result.stdout + result.stderr
    except subprocess.TimeoutExpired:
        output = "ERROR: command timed out"
    except FileNotFoundError:
        # systemd not available just run we already have protection
        print("[agent] systemd-run not found, falling back to direct exec")
        try:
            result = subprocess.run(
                ["podman", "exec", CONTAINER_NAME,
                 "timeout", str(timeout_secs), "bash", "-c", command],
                capture_output=True, text=True, timeout=timeout_secs + 5,
            )
            output = result.stdout + result.stderr
        except subprocess.TimeoutExpired:
            output = "ERROR: command timed out"
    except Exception as e:
        output = f"ERROR: {e}"

    # prevent spam
    output = output[:5000]
    print(f"[OUTPUT]\n{output[:300]}{'...' if len(output) > 300 else ''}")
    return output or "(no output)"

def cmd_run(task: str):
    if not container_running():
        print("[agent] Container not running. Starting it now...")
        cmd_create()

    llm = GroqProvider()

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": task},
    ]

    print(f"\n[USER] {task}\n")

    while True:
        response = llm.chat(messages, TOOLS)
        
        if not response.tool_calls:
            print(f"\n[AGENT]\n{response.content}")
            break
        
        if response.tool_calls:
            tool_calls_list = []
            for c in response.tool_calls:
                item = {
                    "id": c.id,
                    "type": "function",
                    "function": {
                        "name": c.name,
                        "arguments": json.dumps(c.arguments)
                    }
                }
                tool_calls_list.append(item)
            extra = {"tool_calls": tool_calls_list}
        else:
            extra = {}

        messages.append({
            "role": "assistant",
            "content": response.content,
            **extra,
        })


        for call in response.tool_calls:
            """ 
                Application code will then execute the tool and create a new message
                with the results. This new message is appended to the conversation
                and sent back to the model.
            """
            if call.name == "bash":
                output = run_in_sandbox(call.arguments["command"])
                messages.append({
                    "role": "tool",
                    "tool_call_id": call.id,
                    "content": output,
                })

def main():
    parser = argparse.ArgumentParser(prog="agent")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("create", help="Build image and create the sandbox container")
    sub.add_parser("attach", help="Open an interactive shell in the container")
    sub.add_parser("kill",   help="Destroy the sandbox container")

    run_p = sub.add_parser("run", help="Run the agent on a task")
    run_p.add_argument("task", nargs="*", help="Task description (or leave blank to prompt)")

    args = parser.parse_args()

    if args.cmd == "create":
        cmd_create()
    elif args.cmd == "attach":
        cmd_attach()
    elif args.cmd == "kill":
        cmd_kill()
    elif args.cmd == "run":
        task = " ".join(args.task) if args.task else input("Task: ")
        cmd_run(task)

if __name__ == "__main__":
    main()