import asyncio
from functools import partial
from time import monotonic
from uuid import uuid4

from sqlalchemy.exc import SQLAlchemyError
from starlette.concurrency import run_in_threadpool

from app.agent.dispatcher import dispatch
from app.agent.events import emitter
from app.agent.gemini_client import AgentError
from app.agent.guardrails import verify_answer
from app.agent.loop import run_agent
from app.agent.memory import recent_messages
from app.agent.tool_registry import TOOLS
from app.database.models import AgentRun, Conversation, Message, ToolExecution
from app.schemas.agent import FinalAnswer, RunMetrics
from app.schemas.chat import ChatResponse
from app.services.conversation_service import create, reserve
from app.services.quick_replies import quick_reply
from app.utils.logger import log
from app.utils.timer import elapsed_ms


class ChatService:
    def __init__(self, sessions, settings, gateway):
        self.sessions = sessions
        self.settings = settings
        self.gateway = gateway

    def begin(self, request, visitor):
        reply = quick_reply(request.message)
        with self.sessions.begin() as session:
            run_id = uuid4().hex
            conversation_id = request.conversation_id or create(session, visitor, request.message[:65]).id
            conversation = reserve(session, visitor, conversation_id, run_id, self.settings.agent_timeout)
            if conversation.title == "New conversation":
                conversation.title = request.message[:65]
            session.add(Message(conversation_id=conversation_id, role="user", content=request.message))
            model_name = self.settings.gemini_model if reply is None else "local"
            run = AgentRun(id=run_id, conversation_id=conversation_id, status="running", model_name=model_name)
            session.add(run)
            session.flush()
            history = []
            if reply is None:
                history = recent_messages(session, conversation_id, self.settings.max_history_messages)
            return RunMetrics.model_validate(run), history, reply

    def execute(self, run_id, name, arguments):
        with self.sessions() as session:
            execution = dispatch(session, name, arguments)
        with self.sessions.begin() as session:
            session.add(ToolExecution(agent_run_id=run_id, tool_name=name, arguments=arguments,
                                      result=execution.result, status=execution.status,
                                      execution_time_ms=execution.execution_time_ms))
        return execution

    def validate(self, answer, evidence):
        with self.sessions() as session:
            return verify_answer(session, answer, evidence)

    def finish(self, metrics, answer):
        with self.sessions.begin() as session:
            run = session.get(AgentRun, metrics.id)
            if not run:
                return
            for field in ("status", "total_iterations", "total_tool_calls", "input_tokens", "output_tokens", "execution_time_ms"):
                setattr(run, field, getattr(metrics, field))
            conversation = session.get(Conversation, metrics.conversation_id)
            if conversation.active_run_id == metrics.id:
                conversation.active_run_id = None
                conversation.active_until = None
                if answer is not None:
                    session.add(Message(conversation_id=conversation.id, role="assistant", content=answer.text,
                                        details=answer.model_dump(mode="json")))

    async def run(self, metrics, history, reply, request_id, publish) -> ChatResponse:
        started = monotonic()
        emit_event = emitter(metrics.id, publish)

        def emit(event_type, **data):
            fields = {key: data[key] for key in (
                "iteration", "duration_ms", "input_tokens", "output_tokens", "status",
                "total_iterations", "total_tool_calls", "execution_time_ms", "product_count",
            ) if key in data}
            if "tool" in data:
                fields["tool"] = data["tool"] if data["tool"] in TOOLS else "unregistered"
            log(event_type, request_id=request_id, conversation_id=metrics.conversation_id,
                run_id=metrics.id, model=metrics.model_name, **fields)
            emit_event(event_type, **data)

        emit("run_started", conversation_id=metrics.conversation_id, model_name=metrics.model_name)
        answer = None
        try:
            if reply is None:
                async with asyncio.timeout(self.settings.agent_timeout):
                    answer = await run_agent(
                        self.settings, self.gateway, history, metrics, emit,
                        partial(run_in_threadpool, self.execute, metrics.id),
                        partial(run_in_threadpool, self.validate))
            else:
                answer = FinalAnswer(text=reply)
            metrics.status = "completed"
        except (AgentError, TimeoutError) as error:
            metrics.status = "failed"
            message = str(error) if isinstance(error, AgentError) else "The agent reached its overall time limit."
            answer = FinalAnswer(text=message)
            emit("error", message=message)
        except asyncio.CancelledError:
            metrics.status = "cancelled"
            answer = FinalAnswer(text="Response stopped.")
            raise
        except Exception as error:
            metrics.status = "failed"
            log("agent_exception", request_id=request_id, run_id=metrics.id, error_type=type(error).__name__)
            answer = FinalAnswer(text="The assistant could not complete the request. Please try again.")
            emit("error", message=answer.text)
        finally:
            metrics.execution_time_ms = elapsed_ms(started)
            try:
                await run_in_threadpool(self.finish, metrics, answer)
            except SQLAlchemyError as error:
                log("run_persistence_failed", request_id=request_id, run_id=metrics.id, error_type=type(error).__name__)
                if metrics.status != "cancelled":
                    metrics.status = "failed"
                    answer = FinalAnswer(text="The database could not save the response. Please try again.")
                    emit("error", message=answer.text)
            if metrics.status == "cancelled":
                emit("run_completed", **metrics.model_dump(mode="json", exclude={"id", "conversation_id"}))
        if answer.recommendations or answer.comparison:
            emit("recommendation", **answer.model_dump(mode="json"))
        emit("final_response", **answer.model_dump(mode="json"))
        emit("run_completed", **metrics.model_dump(mode="json", exclude={"id", "conversation_id"}))
        return ChatResponse(conversation_id=metrics.conversation_id, answer=answer, run=metrics)
