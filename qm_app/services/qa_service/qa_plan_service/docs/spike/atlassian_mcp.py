import asyncio
from pathlib import Path
import sys
from agents import Agent, Runner
from agents.mcp import MCPServerStdio
from contextlib import redirect_stdout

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
ensure_openai_client_initialized()

# https://github.com/sooperset/mcp-atlassian


async def main():
    # 1. Define the Atlassian MCP Server configuration
    # Note: Using 'uvx' is the cleanest way to run MCP servers without manual installation
    atlassian_server = MCPServerStdio(
        name="Atlassian",
        params={
            "command": "uvx",
            "args": ["mcp-atlassian",
                     "--enabled-tools",
                     "confluence_search,confluence_get_page,confluence_create_page,confluence_update_page,jira_get_issue,jira_search,jira_update_issue"],
            "env": {
                "JIRA_URL": settings.JIRA_SERVER,
                "JIRA_USERNAME": settings.JIRA_EMAIL,
                "JIRA_API_TOKEN": settings.JIRA_API_TOKEN,
                "CONFLUENCE_URL": settings.CONFLUENCE_SERVER,
                "CONFLUENCE_USERNAME": settings.JIRA_EMAIL,
                "CONFLUENCE_API_TOKEN": settings.JIRA_API_TOKEN,
            }
        },
        client_session_timeout_seconds=60.0
    )

    # 2. Use the MCP server in an async context
    async with atlassian_server as mcp_atlassian:
        # Create an agent and provide the MCP server
        # The agent will automatically discover tools like jira_search, confluence_get_page, etc.
        agent = Agent(
            name="Atlassian Assistant",
            instructions="You are an expert at managing Jira tasks and Confluence docs.",
            mcp_servers=[mcp_atlassian],
            model="gpt-4o-mini"
        )

        # 3. Run the agent
        user_prompt = "Analyze the confluence page https://microstrategy.atlassian.net/wiki/spaces/~6102bba3ec92ab007082a489/pages/5691999229/Inergate+the+Application+Content+Group+into+WebStation and find all the jira links and github links"
        result = await Runner.run(agent, user_prompt)
        with redirect_stdout(sys.stderr):
            print(f"Agent Response: {result.final_output}")

if __name__ == "__main__":
    asyncio.run(main())
