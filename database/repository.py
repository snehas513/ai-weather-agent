import uuid

from database.connection import SessionLocal
from database.models import (
    Conversation,
    ConversationMessage,
    ToolResult
)



def create_conversation():
    conversation_id = str(uuid.uuid4())

    with SessionLocal() as session:
        conversation = Conversation(id=conversation_id)

        session.add(conversation)
        session.commit()

    return conversation_id

def save_message(conversation_id: str, role: str, content: str):
    with SessionLocal() as session:
        message = ConversationMessage(
            conversation_id=conversation_id,
            role=role,
            content=content
        )

        session.add(message)
        session.commit()

        return message.id


def save_tool_result(
    conversation_id: str,
    message_id: int,
    tool: str,
    arguments: dict,
    result: dict | list | str | int | float | bool | None,
    status: str,
    error: dict | None = None
):
    with SessionLocal() as session:
        tool_result = ToolResult(
            conversation_id=conversation_id,
            message_id=message_id,
            tool=tool,
            arguments=arguments,
            result=result,
            status=status,
            error=error
        )

        session.add(tool_result)
        session.commit()

        return tool_result.id


def get_conversation_messages(conversation_id: str, limit: int = 6):
    with SessionLocal() as session:
        messages = (
            session.query(ConversationMessage)
            .filter(
                ConversationMessage.conversation_id == conversation_id
            )
            .order_by(
                ConversationMessage.created_at.desc(),
                ConversationMessage.id.desc()
            )
            .limit(limit)
            .all()
        )

        messages.reverse()

        return [
            {
                "role": message.role,
                "content": message.content
            }
            for message in messages
        ]

def get_conversation_tool_results(conversation_id: str, limit: int = 6):
    with SessionLocal() as session:
        results = (
            session.query(ToolResult, ConversationMessage)
            .join(
                ConversationMessage,
                ToolResult.message_id == ConversationMessage.id
            )
            .filter(
                ToolResult.conversation_id == conversation_id,
                ToolResult.status == "success"
            )
            .order_by(
                ToolResult.created_at.desc(),
                ToolResult.id.desc()
            )
            .limit(limit)
            .all()
        )

        results.reverse()

        return [
            {
                "user_request": message.content,
                "tool": item.tool,
                "arguments": item.arguments,
                "result": item.result
            }
            for item, message in results
        ]


def get_latest_conversation_id():
    with SessionLocal() as session:
        conversation = (
            session.query(Conversation)
            .order_by(Conversation.created_at.desc())
            .first()
        )

        return conversation.id if conversation else None