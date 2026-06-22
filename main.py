import asyncio, logging, json, os
from dotenv import load_dotenv

from aiogram import Bot, Dispatcher
from aiogram.filters import Command, CommandStart
from aiogram import F, types

from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.types import InlineKeyboardButton

load_dotenv()
TOKEN=os.getenv("TOKEN")
bot = Bot(token=TOKEN)
dp = Dispatcher()

def update_user_map(user_id, username):
    if not username:
        return
    username_lower = f"@{username.lower()}"
    try:
        with open("data/users_map.json", "r", encoding="utf-8") as f:
            mapping = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        mapping = {}
    mapping[username_lower] = user_id
    with open("data/users_map.json", "w", encoding="utf-8") as f:
        json.dump(mapping, f, indent=4, ensure_ascii=False)


@dp.message(CommandStart())
async def start(message: types.Message):
    update_user_map(message.from_user.id, message.from_user.username)
    await message.answer("Привет! Я дроч бот. Ты можешь делиться с друзьями на что фапаешь\n" \
                        "Чтобы добавить друга напиши <i>/add @username</i>\n" 
                        "Чтобы удалить друга напиши <i>/del @username</i>\n"
                        "Обязательно через @!!\n"
                        "Удачно пофапать!", parse_mode="HTML")
    try:
        with open("data/db.json", "r", encoding="utf-8") as f:
            data = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        data = {}
    user_id_str = str(message.from_user.id)
    if user_id_str not in data:
        data[user_id_str] = []
        with open("data/db.json", "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4, ensure_ascii=False)

@dp.message(Command("add"))
async def add_friend(message: types.Message):
    # 1. Объявляем основные переменные в самом начале функции
    friend_username = message.text.replace("/add", "").strip()
    my_id = message.from_user.id
    user_id_str = str(my_id)
    
    # Читаем базы данных
    try:
        with open("data/db.json", "r", encoding="utf-8") as f:
            data = json.load(f)
        with open("data/users_map.json", "r", encoding="utf-8") as f:
            mapping = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        data = {}
        mapping = {}

    # Получаем юзернейм текущего пользователя в нижнем регистре без @ для поиска
    my_username_lower = message.from_user.username.lower() if message.from_user.username else None

    # --- ВАРИАНТ 1: ЕСЛИ ПОЛЬЗОВАТЕЛЬ НАПИСАЛ ПРОСТО /add (Выводим клавиатуру заявок) ---
    if not friend_username:
        # Находим «активные заявки»: кто добавил нас, но кого нет у нас в друзьях
        incoming_requests = []
        my_friends_lower = [f.lower() for f in data.get(user_id_str, [])]

        # Бежим по всей базе db.json
        for potential_friend_id_str, friends_list in data.items():
            # Пропускаем самого себя
            if potential_friend_id_str == user_id_str:
                continue
            
            # Проверяем, добавил ли этот человек нас (по нашему юзернейму)
            friends_list_lower = [f.lower() for f in friends_list]
            
            if my_username_lower and f"@{my_username_lower}" in friends_list_lower:
                # Нас добавили! Ищем юзернейм этого человека в users_map.json по его ID
                friend_username_found = None
                for name, uid in mapping.items():
                    if str(uid) == potential_friend_id_str:
                        friend_username_found = name  # Он уже с @ и в нижнем регистре
                        break
                
                # Если нашли юзернейм и мы его ЕЩЁ не добавили — это активная заявка
                if friend_username_found and friend_username_found not in my_friends_lower:
                    incoming_requests.append(friend_username_found)

        # Если входящих заявок нет
        if not incoming_requests:
            return await message.answer(
                "У тебя нет активных заявок в друзья!\n"
                "Чтобы добавить кого-то конкретного, напиши: <i>/add @username</i>", 
                parse_mode="HTML"
            )

        # Создаем инлайн-клавиатуру для принятия заявок
        builder = InlineKeyboardBuilder()
        for requester in incoming_requests:
            builder.row(InlineKeyboardButton(
                text=f"✅ Принять от {requester}", 
                callback_data=f"accept_friend:{requester}"
            ))

        return await message.answer(
            "<b>Входящие заявки в друзья:</b>\nВыбери пользователя, чтобы ответить взаимностью!", 
            reply_markup=builder.as_markup(),
            parse_mode="HTML"
        )
        
    # --- ВАРИАНТ 2: ЛОГИКА ТЕКСТОВОГО ДОБАВЛЕНИЯ (если пользователь написал /add @username) ---
    if not friend_username.startswith("@"):
        return await message.answer(
            "Пожалуйста, укажи имя пользователя друга через @\nПример: <i>/add @username</i>", 
            parse_mode="HTML"
        )

    if user_id_str not in data:
        data[user_id_str] = []

    friends_lower = [f.lower() for f in data[user_id_str]]
    if friend_username.lower() in friends_lower:
        return await message.answer(f"{friend_username} уже добавлен в твой список друзей.")

    # Добавляем друга в список текущего пользователя
    data[user_id_str].append(friend_username)
    
    with open("data/db.json", "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)
        
    await message.answer(f"{friend_username} успешно добавлен в твой список друзей!")


@dp.message(Command("del"))
async def del_friend(message: types.Message):
    # Очищаем текст от команды
    friend_username = message.text.replace("/del", "").strip()
    
    # Читаем базу данных
    try:
        with open("data/db.json", "r", encoding="utf-8") as f:
            data = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        data = {}

    user_id = str(message.from_user.id)
    user_friends = data.get(user_id, [])

    # Если пользователь не ввел юзернейм после /del
    if not friend_username:
        if not user_friends:
            return await message.answer("Твой список друзей пуст, удалять некого!")
        
        # Создаем инлайн-клавиатуру
        builder = InlineKeyboardBuilder()
        
        for friend in user_friends:
            # Префикс 'delete_friend:' нужен, чтобы хэндлер ниже понял, что это за кнопка
            builder.row(InlineKeyboardButton(
                text=f"❌ Удалить {friend}", 
                callback_data=f"delete_friend:{friend}"
            ))
            
        return await message.answer(
            "Выбери друга из списка для удаления:", 
            reply_markup=builder.as_markup()
        )
        
    # --- ЛОГИКА СТАРОГО УДАЛЕНИЯ (если пользователь всё же написал /del @username текстом) ---
    if not friend_username.startswith("@"):
        return await message.answer(
            "Пожалуйста, укажи имя пользователя друга через @\nПример: <i>/del @username</i>", 
            parse_mode="HTML"
        )

    if not user_friends:
        return await message.answer(f"{friend_username} не найден в твоем списке друзей.")

    # Ищем элемент без учета регистра букв
    target_item = None
    for friend in user_friends:
        if friend.lower() == friend_username.lower():
            target_item = friend
            break

    if not target_item:
        return await message.answer(f"{friend_username} не найден в твоем списке друзей.")

    data[user_id].remove(target_item)
    
    with open("data/db.json", "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)
        
    await message.answer(f"{target_item} успешно удален из твоего списка друзей!")

@dp.message(Command("list"))
async def list_friends(message: types.Message):
    try:
        with open("data/db.json", "r", encoding="utf-8") as f:
            data = json.load(f)
        with open("data/users_map.json", "r", encoding="utf-8") as f:
            mapping = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return await message.answer("База данных пуста.")

    my_id = message.from_user.id
    my_id_str = str(my_id)
    
    if my_id_str not in data or not data[my_id_str]:
        return await message.answer("У тебя нет друзей в списке.")

    friends_info = []
    
    # В data[my_id_str] сейчас лежат юзернеймы: ["@nick1", "@nick2"]
    for friend_username in data[my_id_str]:
        uname = friend_username.lower()
        
        # 1. Получаем ID друга из маппинга
        friend_id = mapping.get(uname)
        
        if not friend_id:
            # Бот вообще не знает, кто это (юзер не запускал бота)
            friends_info.append(f"❌ {friend_username} (не запустил бота)")
            continue

        # 2. ПРОВЕРКА ВЗАИМНОСТИ
        friends_of_friend = data.get(str(friend_id), [])
        
        # Проверяем, есть ли МЫ у него в списке (по ID или по нашему юзернейму)
        # В зависимости от того, что вы храните в списках. 
        # Если в списках лежат юзернеймы, проверяем наличие нашего @username
        my_username = f"@{message.from_user.username}".lower() if message.from_user.username else "none"
        
        is_mutual = (my_id in friends_of_friend or 
                     my_id_str in friends_of_friend or 
                     my_username in [n.lower() for n in friends_of_friend])

        if is_mutual:
            friends_info.append(f"✅ {friend_username} (взаимно)")
        else:
            friends_info.append(f"⌛ {friend_username} (не добавил тебя)")

    response = "Твои друзья:\n\n" + "\n".join(friends_info)
    await message.answer(response)
    
    await message.answer(
        "💡 Сообщения уходят только тем, кто помечен ✅.\n"
        "Если стоит ⌛ — попроси друга тоже прописать /add.\n"
        "Если стоит ❌ — это значит, что друг не запускал бота и не может получать уведомления."
    )

from aiogram import F

@dp.callback_query(F.data.startswith("delete_friend:"))
async def process_delete_friend_callback(callback: types.CallbackQuery):
    # Достаем юзернейм из callback_data (все, что идет после двоеточия)
    friend_to_delete = callback.data.split(":")[1]
    user_id = str(callback.from_user.id)

    # Читаем базу данных
    try:
        with open("data/db.json", "r", encoding="utf-8") as f:
            data = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        data = {}

    user_friends = data.get(user_id, [])

    # Ищем друга в списке (на всякий случай с защитой по регистру)
    target_item = None
    for friend in user_friends:
        if friend.lower() == friend_to_delete.lower():
            target_item = friend
            break

    if target_item:
        data[user_id].remove(target_item)
        with open("data/db.json", "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4, ensure_ascii=False)
        
        # Всплывающее уведомление в Telegram сверху экрана
        await callback.answer(f"Пользователь {target_item} удален")
        
        # Меняем текст самого сообщения с кнопками на отчет об успешном удалении
        await callback.message.edit_text(f"Пользователь {target_item} успешно удален из твоего списка друзей!")
    else:
        await callback.answer("Этот пользователь не найден в твоем списке друзей.", show_alert=True)
        # Убираем кнопки, так как данные устарели
        await callback.message.edit_text("Ошибка: этот друг уже был удален ранее.")
@dp.callback_query(F.data.startswith("accept_friend:"))
async def process_accept_friend_callback(callback: types.CallbackQuery):
    # Достаем юзернейм того, кто кидал заявку (например, @furryfan2011)
    friend_to_add = callback.data.split(":")[1]
    user_id_str = str(callback.from_user.id)

    # Читаем базу данных
    try:
        with open("data/db.json", "r", encoding="utf-8") as f:
            data = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        data = {}

    if user_id_str not in data:
        data[user_id_str] = []

    friends_lower = [f.lower() for f in data[user_id_str]]
    
    # Проверяем, не приняли ли мы её уже каким-то образом
    if friend_to_add.lower() not in friends_lower:
        # Добавляем друга в наш список
        data[user_id_str].append(friend_to_add)
        
        with open("data/db.json", "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4, ensure_ascii=False)
            
        await callback.answer(f"Заявка от {friend_to_add} принята!")
        await callback.message.edit_text(f"Ты успешно добавил {friend_to_add} в ответ! Теперь ваша дружба взаимна. 🎉")
    else:
        await callback.answer("Этот пользователь уже есть в твоем списке друзей.", show_alert=True)
        await callback.message.edit_text("Заявка уже была принята ранее.")

@dp.message(F.text | F.photo | F.video)
async def forward_media(message: types.Message):
    # 1. Читаем файлы баз данных
    try:
        with open("data/db.json", "r", encoding="utf-8") as f:        
            data = json.load(f)
        with open("data/users_map.json", "r", encoding="utf-8") as f:
            mapping = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return await message.answer("База данных пуста или не найдена.")

    my_id = message.from_user.id
    my_id_str = str(my_id)
    
    if my_id_str not in data or not data[my_id_str]:
        return await message.answer("У вас еще нет добавленных друзей!")

    user_name = f"@{message.from_user.username}" if message.from_user.username else message.from_user.full_name
    usrs = 0

    # Определяем, что именно отправил пользователь для вывода в консоль (опционально)
    media_type = "текст"
    if message.photo:
        media_type = "фото"
    elif message.video:
        media_type = "видео"

    # 2. Перебираем список друзей текущего пользователя
    for friend_username in data[my_id_str]:
        # Получаем ID друга из карты юзернеймов
        friend_id = mapping.get(friend_username.lower())
        
        if not friend_id:
            print(f"Пользователь {friend_username} не найден в data/users_map.json. Пропускаем.")
            continue 

        # 3. ПРОВЕРКА ВЗАИМНОСТИ ЧЕРЕЗ ID
        friends_of_friend_usernames = data.get(str(friend_id), [])
        friends_of_friend_ids = []
        for username in friends_of_friend_usernames:
            f_id = mapping.get(username.lower())
            if f_id:
                friends_of_friend_ids.append(f_id)

        # Если дружба взаимна, отправляем контент
        if my_id in friends_of_friend_ids:
            try:
                # Сначала отправляем текст-уведомление
                notification_text = (
                    f"❗️❗️❗️ПОДРОЧЕНО❗️❗️❗️\n\n"
                    f"Пользователь {user_name} пофапал!\n"
                    f"Вот негодник! 👇"
                )
                await bot.send_message(chat_id=friend_id, text=notification_text)
                
                # Затем отправляем точную копию сообщения пользователя (текст, фото или видео)
                await message.send_copy(chat_id=friend_id)
                usrs += 1
                
            except Exception as e:
                print(f"ID {friend_id} для {friend_username} недоступен (блокировка/удаление): {e}")
        else:
            print(f"Пользователь {friend_username} не добавил вас в ответ. Пропускаем.")

    # 4. Итоговый ответ пользователю
    if usrs > 0:
        await message.answer(f"Уведомление и медиа отправлены {usrs} взаимным друзьям!")
    else:
        await message.answer("Уведомление не отправлено: либо взаимных друзей нет, либо они заблокировали бота.")

async def main():
    await dp.start_polling(bot)
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print('Бот выключен')
    except Exception:
        logging.exception("Бот остановлен из-за ошибки")
        raise