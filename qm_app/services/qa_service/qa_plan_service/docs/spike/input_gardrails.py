from pydantic import BaseModel
import asyncio
from agents import (
    Agent,
    GuardrailFunctionOutput,
    InputGuardrailTripwireTriggered,
    RunContextWrapper,
    Runner,
    TResponseInputItem,
    input_guardrail,
    ModelSettings
)
# Setup Django
import os
import django
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "quality_management.settings")
django.setup()
from django.conf import settings
from agents.extensions.models.litellm_model import LitellmModel


class MathHomeworkOutput(BaseModel):
    is_math_homework: bool
    reasoning: str


guardrail_agent = Agent(
    name="Guardrail check",
    model=LitellmModel(model="openrouter/meta-llama/llama-3.3-70b-instruct", base_url="https://openrouter.ai/api/v1", api_key=settings.OPENROUTER_API_KEY),
    instructions="Check if the user is asking you to do their math homework.",
    output_type=MathHomeworkOutput,
    model_settings=ModelSettings(include_usage=True),
)


@input_guardrail
async def math_guardrail(
    ctx: RunContextWrapper[None], agent: Agent, input: str | list[TResponseInputItem]
) -> GuardrailFunctionOutput:
    result = await Runner.run(guardrail_agent, input, context=ctx.context)

    return GuardrailFunctionOutput(
        output_info=result.final_output,
        tripwire_triggered=result.final_output.is_math_homework,
    )


agent = Agent(
    name="Customer support agent",
    instructions="You are a customer support agent. You help customers with their questions.",
    model=LitellmModel(model="openrouter/meta-llama/llama-3.3-70b-instruct", base_url="https://openrouter.ai/api/v1", api_key=settings.OPENROUTER_API_KEY),
    input_guardrails=[math_guardrail],
    model_settings=ModelSettings(include_usage=True),
)


async def main():
    # This should trip the guardrail
    try:
        await Runner.run(agent, "Hello, can you help me solve for x: 2x + 3 = 11?")
        print("Guardrail didn't trip - this is unexpected")

    except InputGuardrailTripwireTriggered:
        print("Math homework guardrail tripped")

if __name__ == "__main__":
    asyncio.run(main())
