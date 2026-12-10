import asyncio
from contextlib import suppress

from fastapi import APIRouter, Request, Response
from fastapi.responses import StreamingResponse
from starlette.concurrency import run_in_threadpool

from app.dependencies import Visitor
from app.schemas.chat import ChatRequest, ChatResponse

router = APIRouter(prefix="/api/chat", tags=["chat"])


@router.post("", response_model=ChatResponse)
async def chat(body: ChatRequest, request: Request, visitor: Visitor):
    service = request.app.state.chat
    metrics, history, reply = await run_in_threadpool(service.begin, body, visitor)
    task = asyncio.create_task(service.run(metrics, history, reply, request.state.request_id, lambda event: None))

    async def wait_for_disconnect():
        while (await request.receive())["type"] != "http.disconnect":
            pass

    watcher = asyncio.create_task(wait_for_disconnect())
    try:
        await asyncio.wait({task, watcher}, return_when=asyncio.FIRST_COMPLETED)
        if task.done():
            return task.result()
        return Response(status_code=499)
    finally:
        watcher.cancel()
        if not task.done():
            task.cancel()
            with suppress(asyncio.CancelledError):
                await asyncio.shield(task)


@router.post("/stream")
async def stream_chat(body: ChatRequest, request: Request, visitor: Visitor):
    service = request.app.state.chat
    metrics, history, reply = await run_in_threadpool(service.begin, body, visitor)

    async def stream():
        queue = asyncio.Queue()
        task = asyncio.create_task(service.run(metrics, history, reply, request.state.request_id, queue.put_nowait))
        task.add_done_callback(lambda _: queue.put_nowait(None))
        try:
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=10)
                except TimeoutError:
                    yield ": heartbeat\n\n"
                    continue
                if event is None:
                    await task
                    return
                yield event.sse()
        finally:
            if not task.done():
                task.cancel()
            with suppress(asyncio.CancelledError):
                await asyncio.shield(task)

    return StreamingResponse(stream(), media_type="text/event-stream", headers={
        "Cache-Control": "no-cache", "X-Accel-Buffering": "no",
    })
