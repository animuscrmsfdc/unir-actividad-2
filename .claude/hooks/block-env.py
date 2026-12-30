import json
import re
import sys

data = json.load(sys.stdin)
tool_name = data.get("tool_name", "")
tool_input = data.get("tool_input", {})

if tool_name in {"Read", "Bash"}:
    text = json.dumps(tool_input)
    env_suffix = "." + "env"
    pattern = re.compile(
        r"(?<![\w-])" + re.escape(env_suffix)
        + r"(?!\.example|\.sample|\.template)(?![\w-])"
        r"|"
        + re.escape(env_suffix)
        + r"\.(?!example|sample|template)\w+"
    )

    if pattern.search(text):
        print("Operation blocked: access to environment files.", file=sys.stderr)
        sys.exit(2)
