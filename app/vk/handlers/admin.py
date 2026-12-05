import structlog
from vkbottle import VKAPIError
from vkbottle.bot import BotLabeler
from vkbottle_types.events import GroupEventType, GroupTypes

from app.core.enums import Platform, UserRole
from app.database.session import session_scope
from app.services.user import UserService
from app.vk.markups import directions, group_menu, teacher_menu, teachers


router = BotLabeler()
log = structlog.get_logger()

# Команды, которые админ сообщества пишет пользователю прямо в диалоге от имени группы.
ROLE_COMMANDS = {
    "/teacher": UserRole.TEACHER,
    "/student": UserRole.STUDENT,
}

ROLE_TITLES = {
    UserRole.TEACHER: "преподаватель",
    UserRole.STUDENT: "студент",
}


@router.raw_event(GroupEventType.MESSAGE_REPLY, dataclass=GroupTypes.MessageReply)
async def role_command_handler(event: GroupTypes.MessageReply) -> None:
    """Меняет роль пользователя, когда админ пишет ему /teacher или /student в диалоге сообщества.

    Исходящие сообщения сообщества приходят событием message_reply (его нужно включить в настройках Long Poll API).
    Сообщения самого бота тоже приходят этим событием, но у них нет admin_author_id.
    """

    msg = event.object
    role = ROLE_COMMANDS.get((msg.text or "").strip().lower())
    if role is None or not msg.admin_author_id or msg.peer_id >= 2_000_000_000:
        return

    api = event.ctx_api
    user_id = msg.peer_id

    async with session_scope() as session:
        service = await UserService.create(session, Platform.VK, user_id)
        old_role = service.get_user_role()
        await service.set_user_role(role)

    log.info(
        "admin.role_changed",
        admin_id=msg.admin_author_id,
        target_user_id=user_id,
        old_role=old_role,
        role=role,
    )

    # Убираем команду из диалога, чтобы пользователь видел только сообщение о смене роли.
    try:
        await api.messages.delete(peer_id=user_id, cmids=[msg.conversation_message_id], delete_for_all=True)
    except VKAPIError:
        log.warning("admin.command_delete_failed", target_user_id=user_id)

    is_teacher = role == UserRole.TEACHER
    await api.messages.send(
        peer_id=user_id,
        random_id=0,
        message=f"Вам назначена роль: {ROLE_TITLES[role]}.",
        keyboard=teacher_menu() if is_teacher else group_menu(),
    )
    await api.messages.send(
        peer_id=user_id,
        random_id=0,
        message="Выбери себя:",
        keyboard=teachers() if is_teacher else directions(),
    )
