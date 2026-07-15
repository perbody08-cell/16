from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, ConversationHandler
from sqlalchemy.ext.asyncio import AsyncSession
from database.crud import get_prompts, update_user_prompt, update_user_knowledge, get_user_stats, get_or_create_user

ENTERING_CUSTOM_PROMPT, ENTERING_KNOWLEDGE = range(2)

async def settings_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    if query:
        await query.answer()
    from keyboards.inline import settings_menu_keyboard
    text = (
        "⚙️ Настройки\n\n"
        "Здесь вы можете настроить оба режима работы бота:\n\n"
        "💼 Business Mode — как бот отвечает от вашего имени\n"
        "🤖 Direct Mode — как бот общается с вами напрямую"
    )
    if query:
        await query.edit_message_text(text, reply_markup=settings_menu_keyboard())
    else:
        await update.message.reply_text(text, reply_markup=settings_menu_keyboard())

async def select_prompt_business(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    factory = context.bot_data["db_session_factory"]
    session: AsyncSession = factory()
    try:
        prompts = await get_prompts(session, category="business")
        keyboard = []
        for prompt in prompts:
            keyboard.append([InlineKeyboardButton(f"{prompt.name}", callback_data=f"prompt_business_{prompt.id}")])
        keyboard.append([InlineKeyboardButton("🔙 Назад", callback_data="settings")])
        await query.edit_message_text("🎭 Выберите стиль для Business Mode:\n\nЭто определит, как бот будет отвечать от вашего имени в личных чатах.", reply_markup=InlineKeyboardMarkup(keyboard))
    finally:
        await session.close()

async def select_prompt_direct(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    factory = context.bot_data["db_session_factory"]
    session: AsyncSession = factory()
    try:
        prompts = await get_prompts(session, category="direct")
        keyboard = []
        for prompt in prompts:
            keyboard.append([InlineKeyboardButton(f"{prompt.name}", callback_data=f"prompt_direct_{prompt.id}")])
        keyboard.append([InlineKeyboardButton("🔙 Назад", callback_data="settings")])
        await query.edit_message_text("🎭 Выберите стиль для Direct Mode:\n\nЭто определит, как я буду общаться с вами напрямую.", reply_markup=InlineKeyboardMarkup(keyboard))
    finally:
        await session.close()

async def prompt_selected(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data.split("_")
    mode = data[1]
    prompt_id = int(data[2])
    factory = context.bot_data["db_session_factory"]
    session: AsyncSession = factory()
    try:
        user = await get_or_create_user(session, telegram_id=update.effective_user.id)
        from database.crud import get_prompt_by_id
        prompt = await get_prompt_by_id(session, prompt_id)
        await update_user_prompt(session, user.id, prompt_id)
        mode_text = "Business Mode" if mode == "business" else "Direct Mode"
        await query.edit_message_text(f"✅ Стиль «{prompt.name}» выбран для {mode_text}!\n\nОписание: {prompt.description or 'Нет описания'}\n\nПромпт: {prompt.system_prompt[:200]}...", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data="settings")]]))
    finally:
        await session.close()

async def custom_prompt_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await query.edit_message_text("✏️ Напишите свой промпт\n\nОпишите, как бот должен отвечать.\n\n💼 Для Business Mode:\n«Отвечай кратко, используй сленг типа 'крч', 'типа'. Любишь эмодзи 😎. С друзьями — неформально.»\n\n🤖 Для Direct Mode:\n«Общайся как мудрый наставник, давай развёрнутые советы, используй примеры из жизни.»\n\nОтправьте текст или /cancel для отмены.")
    return ENTERING_CUSTOM_PROMPT

async def custom_prompt_received(update: Update, context: ContextTypes.DEFAULT_TYPE):
    factory = context.bot_data["db_session_factory"]
    session: AsyncSession = factory()
    try:
        user = await get_or_create_user(session, telegram_id=update.effective_user.id)
        user.custom_prompt = update.message.text
        await session.commit()
        await update.message.reply_text(f"✅ Промпт сохранён!\n\nТекст: {update.message.text[:200]}...", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 В настройки", callback_data="settings")]]))
    finally:
        await session.close()
    return ConversationHandler.END

async def knowledge_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    factory = context.bot_data["db_session_factory"]
    session: AsyncSession = factory()
    try:
        user = await get_or_create_user(session, telegram_id=update.effective_user.id)
        knowledge = user.global_knowledge or {}
        knowledge_text = "\n".join([f"• {k}: {v}" for k, v in knowledge.items()]) or "Пока нет записей."
        keyboard = [[InlineKeyboardButton("➕ Добавить/изменить", callback_data="knowledge_edit")], [InlineKeyboardButton("🔙 Назад", callback_data="settings")]]
        await query.edit_message_text(f"🧠 База знаний\n\nЭта информация используется в обоих режимах:\n\n{knowledge_text}\n\n💼 Business: помогает боту отвечать правдоподобно от вашего имени\n🤖 Direct: помогает мне лучше понимать ваш контекст", reply_markup=InlineKeyboardMarkup(keyboard))
    finally:
        await session.close()

async def knowledge_edit_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await query.edit_message_text("📝 Отправьте информацию о себе\n\nФормат: Ключ - Значение (каждая строка — новый пункт)\n\nПример:\nРабота - Программист в Яндексе\nГород - Москва\nХобби - Играю в футбол по выходным\nСемья - Женат, двое детей\nВозраст - 28 лет\nИнтересы - AI, путешествия, кулинария\n\nОтправьте текст или /cancel")
    return ENTERING_KNOWLEDGE

async def knowledge_received(update: Update, context: ContextTypes.DEFAULT_TYPE):
    factory = context.bot_data["db_session_factory"]
    session: AsyncSession = factory()
    try:
        user = await get_or_create_user(session, telegram_id=update.effective_user.id)
        knowledge = {}
        for line in update.message.text.split("\n"):
            if " - " in line:
                key, value = line.split(" - ", 1)
                knowledge[key.strip()] = value.strip()
        await update_user_knowledge(session, user.id, knowledge)
        await update.message.reply_text(f"✅ База знаний обновлена! ({len(knowledge)} пунктов)", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 В настройки", callback_data="settings")]]))
    finally:
        await session.close()
    return ConversationHandler.END

async def stats_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    factory = context.bot_data["db_session_factory"]
    session: AsyncSession = factory()
    try:
        user = await get_or_create_user(session, telegram_id=update.effective_user.id)
        stats = await get_user_stats(session, user.id)
        await query.edit_message_text(f"📊 Статистика\n\n💼 Business Mode:\n  Контактов: {stats['contacts']}\n  Сессий: {stats['sessions']}\n  Сообщений: {stats['messages']}\n  Подключен: {'✅' if user.is_business_connected else '❌'}\n\n🤖 Direct Mode:\n  Сообщений: {stats['direct_messages']}\n  Включён: {'✅' if user.direct_mode_enabled else '❌'}\n\n⚙️ LLM: {user.llm_provider}", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data="settings")]]))
    finally:
        await session.close()
