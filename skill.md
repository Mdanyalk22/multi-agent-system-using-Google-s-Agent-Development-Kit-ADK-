# skill.md — know-how for this project (ADK 2.14.1 + LiteLLM + Gemma 4)

## Model wiring
```python
from google.adk.models.lite_llm import LiteLlm
model = LiteLlm(model="openai/jwwqblcgkizlhxjjbkcp",
                api_base=os.environ["LEHMUS_API_BASE"],
                api_key=os.environ["LEHMUS_API_KEY"])
```
The `openai/` prefix means OpenAI-compatible chat completions. VPN is required.

## Agents
```python
from google.adk.agents import LlmAgent, LoopAgent
from google.adk.tools import exit_loop          # built-in, sets actions.escalate=True
painter = LlmAgent(name=..., model=model, instruction=..., tools=[fn1, fn2, ...],
                   include_contents="none",
                   before_agent_callback=..., before_model_callback=..., after_agent_callback=...)
loop = LoopAgent(name="art_studio", sub_agents=[painter, critic], max_iterations=30)
```
- Plain Python functions with type hints + docstrings become tools automatically.
- `instruction` supports `{key}` state templating; `{key?}` = optional (empty if missing).
- `output_key="critique"` stores the agent's final text in `session.state["critique"]`.
- LoopAgent prints a DeprecationWarning in 2.14.1; that is expected.

## Sending an image to the model
```python
def before_model_callback(callback_context, llm_request):
    llm_request.contents.append(types.Content(role="user", parts=[
        types.Part(text="Current canvas:"),
        types.Part(inline_data=types.Blob(mime_type="image/png", data=png_bytes))]))
    return None   # None means continue with the (modified) request
```
LiteLLM turns `inline_data` into `{"type":"image_url","image_url":{"url":"data:image/png;base64,..."}}`.
The callback runs before **every** model call, so after each tool call the Painter
sees the updated canvas.

## Running once (no manual loop)
```python
runner = InMemoryRunner(agent=loop, app_name="painter_critic")
session = await runner.session_service.create_session(app_name=..., user_id=..., state={...})
async for event in runner.run_async(user_id=..., session_id=session.id, new_message=content):
    log(event)
```

## Gotchas
- Tool args must be JSON-friendly: use `list[list[int]]` for points, not tuples.
- Clamp coordinates: models sometimes send out-of-range values.
- Gemma can emit text and tool calls together; the agent keeps calling tools until it
  returns a turn with text only.
- Keep the API key in `.env`; `.gitignore` excludes it.
