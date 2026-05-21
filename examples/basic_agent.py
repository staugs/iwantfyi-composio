"""Minimal Composio + OpenAI agent that uses iwant.fyi as a tool source.

Install:
    pip install iwantfyi-composio composio-openai openai

Run:
    IWANT_API_KEY=iwant_ak_... OPENAI_API_KEY=sk-... python examples/basic_agent.py
"""

import os
import sys

from iwantfyi_composio import register_iwantfyi_actions

try:
    from composio_openai import ComposioToolSet
    from openai import OpenAI
except ImportError:
    print(
        "This example requires composio-openai and openai. Install with:\n"
        "  pip install composio-openai openai",
        file=sys.stderr,
    )
    sys.exit(1)


def main() -> None:
    api_key = os.environ.get("IWANT_API_KEY")
    if not api_key:
        print("IWANT_API_KEY not set. Get one at https://iwant.fyi.", file=sys.stderr)
        sys.exit(1)

    toolset = ComposioToolSet()
    count = register_iwantfyi_actions(toolset, api_key=api_key)
    print(f"Registered {count} iwant.fyi actions with Composio\n")

    # Composio's tool format may vary; consult their docs for the exact retrieval call.
    # The pattern is typically: toolset.get_tools(apps=["iwantfyi"]) or similar.
    # For this example, we use the OpenAI function-calling format directly.
    tools = toolset.get_tools(actions=[
        "IWANTFYI_CREATE_WANT",
        "IWANTFYI_RECORD_OUTCOME",
        "IWANTFYI_HEALTH",
    ]) if hasattr(toolset, "get_tools") else []

    if not tools:
        print(
            "Could not retrieve Composio tools. Composio's SDK API has likely changed since this example was written.\n"
            "Use get_iwantfyi_action_definitions() to get the action callables and wire them manually.",
            file=sys.stderr,
        )
        sys.exit(1)

    client = OpenAI()
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        tools=tools,
        messages=[
            {"role": "system", "content": "You are a shopping assistant. Use the iwant.fyi tools to find products for the user."},
            {"role": "user", "content": "I need a 1/4-inch drive torque wrench rated 25-100 ft-lb, under $150, in Brooklyn."},
        ],
    )
    print(response.choices[0].message)


if __name__ == "__main__":
    main()
