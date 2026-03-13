import asyncio
from pathlib import Path
import sys
from agents import Agent, Runner
from agents.mcp import MCPServerStdio


# add to system root
project_root = Path(__file__).parents[5]
sys.path.insert(0, str(project_root))

# Setup Django
import os
import django
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "quality_management.settings")
django.setup()
from django.conf import settings

from qm_app.services.shared.openai_client_setup import ensure_openai_client_initialized
from contextlib import redirect_stdout
ensure_openai_client_initialized()

# https://github.com/github/github-mcp-server


async def main():
    github_server = MCPServerStdio(
        name="GitHub",
        params={
             "command": "github-mcp-server",
             "args": ["stdio"],
             "env": {
                 "GITHUB_PERSONAL_ACCESS_TOKEN": settings.GITHUB_TOKEN,
                 "GITHUB_TOOLSETS": "repos,pull_requests"
             }
        },
        client_session_timeout_seconds=60.0  # Standard 10s is plenty since there's no Docker overhead
    )

    async with github_server as mcp_github:
        agent = Agent(
            name="QA Automation Assistant",
            instructions="Help me manage my QA tasks and automation PRs.",
            mcp_servers=[mcp_github],
            model='gpt-5.2'
        )
        with redirect_stdout(sys.stderr):
            result = await Runner.run(agent, "give details about what changed in  the pr https://github.com/mstr-modules/react-object-selector/pull/369")
            print(result.final_output, result)

if __name__ == "__main__":
    asyncio.run(main())
