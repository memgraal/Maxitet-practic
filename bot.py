import aiohttp
import asyncio
import logging
import sys
from os import getenv
import tempfile
import os
from are_faces_similar import are_faces_similar
from aiogram import F, Bot, Dispatcher, html
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, KeyboardButton, ReplyKeyboardMarkup, ReplyKeyboardRemove, BufferedInputFile, ChatMemberAdministrator, ChatMemberOwner, ChatMember
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from datetime import datetime, timedelta
from io import BytesIO
from db import get_session, User, Photo, fill_matches, SentMatch
from DeepFacialAnalysis import Emotion
from PIL import Image
import random 
from dotenv import load_dotenv
    
load_dotenv() 

TOKEN = getenv("BOT_TOKEN")

logging.basicConfig(level=logging.INFO, stream=sys.stdout)

dp = Dispatcher()


class PhotoState(StatesGroup):
    waiting_for_photo = State()  # ботик ;) ожидает фотографии, ну это такая штука, чтобы фокусировать внимание, пон? ;)


class CollageState(StatesGroup): 
    waiting_for_photo_count = State()
    waiting_for_emotion = State()


class SimilarFacesState(StatesGroup):
    waiting_for_photo_2 = State()
    
# ОСТАЛОСЬ РЕАЛИЗОВАТЬ ФУНКЦИЮ, КОТОРАЯ БУДЕТ СПРАШИВАТЬ ФОТГГРАФИИ КАЖДЫЙ ДЕНЬ


# -------------------------------------------------------------------------------------------------------------------------------------------------------------  КОЛЛАЖ

async def daily_reset_task(): # фоновая задача для обнуления счетчикээээээ, убейте меня пожалуйста, я хочу кушать, но лень вставать cо стула
    while True:
        now = datetime.now()
        next_midnight = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        seconds_until_reset = (next_midnight - now).total_seconds()

        await asyncio.sleep(seconds_until_reset)

        session = get_session()
        users = session.query(User).all()
        for user in users:
            user.daily_photos_sent = 0
        session.commit()
        session.close()
        
# ПРОВЕРКА ЛИГИТНОСТИ ПОЛЬЗОВАТЕЛЯ



#

main_keyboard = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="Отправить фотографию")],
        [KeyboardButton(text="Вернуть коллаж")],
        [KeyboardButton(text="Поиск похожего лица")],
    ],
    resize_keyboard=True,
    one_time_keyboard=True,
    input_field_placeholder="Нажмите кнопку ниже"
)

# -------------------------------------------------------------------------------------------------------------------------------------------------------------
@dp.message(CommandStart()) # Start бота 
async def command_start_handler(message: Message, state: FSMContext) -> None:
        
    kb = [
            [KeyboardButton(text="Отправить фотографию")], # выборы для пользователя, что сделать
            [KeyboardButton(text="Вернуть коллаж")],
            [KeyboardButton(text="Поиск похожего лица")],
        ]
    
    keyboard = ReplyKeyboardMarkup(
        keyboard=kb,
        resize_keyboard=True,
        one_time_keyboard=True,
        input_field_placeholder="Нажмитие кнопку ниже и отправьте мне вашу фотографию..."
    )

    session = get_session() # Создание сессии для базы данных

    tg_user = message.from_user

    username = f"@{tg_user.username}" if tg_user.username else "no_username"

    user = session.query(User).filter_by(id=tg_user.id).first()   # Проверяем наличие крипа ;) в базе данных 

    if not user: # Заносим пользователя в таблицу
        new_user = User(id=tg_user.id, username=username)
        session.add(new_user)
        session.commit()    
        
        await message.answer(f"Привет, {html.bold(message.from_user.full_name)}, я бот, который анализирует твои эмоции!", reply_markup=keyboard)
       
    else: # Если чел уже занесен в базу данных     
        await message.answer("Привет еще раз!", reply_markup=keyboard)  
    
    
    await state.clear()
    

# -------------------------------------------------------------------------------------------------------------------------------------------------------------  Похожие лица

@dp.message(F.text == "Поиск похожего лица")
async def handle_send_user_pic_button(message: Message, state: FSMContext) -> None:
    await message.answer("Пожалуйста, отправьте фотографию.", reply_markup=ReplyKeyboardRemove()) # Удаляем клавиатуру на время отпраки фотографии
    await state.set_state(SimilarFacesState.waiting_for_photo_2)


@dp.message(SimilarFacesState.waiting_for_photo_2, F.photo)
async def photo_receive_handler_2(message: Message, state: FSMContext) -> None:
    
    photo = message.photo[-1]
    session_db = get_session()
    bot = message.bot

    try:
        file_info = await bot.get_file(photo.file_id)
        
        if not file_info:
            await message.answer("Не удалось получить информацию о файле.")
            return

        file_path = file_info.file_path
        file_url = f"https://api.telegram.org/file/bot{bot.token}/{file_path}"

        async with aiohttp.ClientSession() as session_http:
            async with session_http.get(file_url) as resp:
                if resp.status != 200:
                    await message.answer("Не удалось загрузить фото 😢")
                    return
                file_bytes = await resp.read()

        with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp_main:
            tmp_main.write(file_bytes)
            tmp_main.flush()
            tmp_main_path = tmp_main.name

        emotion_analyzer = Emotion(file_bytes)
        
        try:
            emotion_analyzer.analyze()
        except Exception as e:
            print(f"Ошибка в анализе эмоций: {e}")
            await message.answer("Ошибка при анализе лица.")
            return

        photos = session_db.query(Photo).all()
        if not photos:
            await message.answer("Похожих фотографий не найдено.")
            return
        
        similar_found = False  # Флаг для отслеживания, были ли похожие лица
        for db_photo in photos:
            with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp_compare:
                tmp_compare.write(db_photo.file)
                tmp_compare.flush()
                tmp_compare_path = tmp_compare.name

            try:
                result = are_faces_similar(tmp_main_path, tmp_compare_path)
                print(f"[DEBUG] Сравнение {tmp_main_path} и {tmp_compare_path} → {result}")

                if result:
                    sender_user = session_db.query(User).filter_by(username=db_photo.username).first()
                    if not sender_user:
                        print(f"[!] Не найден пользователь-отправитель с username={db_photo.username}")
                        continue
                    
                    # Здесь отправляем фото, если нашли похожие лица
                    receiver_username = "@" + message.from_user.username
                    fill_matches(
                        session=session_db,
                        sender_id=sender_user.username,
                        receiver_id=receiver_username,
                        photo_id=db_photo.id,
                    )

                    await bot.send_photo(
                        chat_id=message.chat.id,
                        photo=db_photo.file_path_telegram_id,
                        caption=f"Похожее лицо найдено ✅"
                    )

                    similar_found = True  # Устанавливаем флаг, что похожие лица найдены

            except Exception as e:
                print(f"Ошибка сравнения лиц: {e}")
            
            os.remove(tmp_compare_path)

        # Если не нашли похожих лиц
        if not similar_found:
            await message.answer("Нет похожих людей")

    except Exception as e:
        print(f"[ERROR] Общая ошибка: {e}")
        await message.answer("Произошла ошибка при обработке фото.")
        
    finally:
        # Удаляем основной временный файл
        if os.path.exists(tmp_main_path):
            os.remove(tmp_main_path)
        session_db.close()
        await state.clear()
        await message.answer("Что будем делать дальше?", reply_markup=main_keyboard)


@dp.message(SimilarFacesState.waiting_for_photo_2) # обработка ошибок
async def wrong_input_handler_2(message: Message):
    await message.answer("Пожалуйста, отправьте именно фотографию.") # если пользователь отправил не фото 
   
   
# -------------------------------------------------------------------------------------------------------------------------------------------------------------   ВЕРНУТЬ КОЛЛАЖ 



@dp.message(F.text == "Вернуть коллаж")
async def handle_get_collage(message: Message, state: FSMContext):
    await state.set_state(CollageState.waiting_for_photo_count)
    await message.answer("Введите, сколько последних фото включить в коллаж (например, 5):", reply_markup=ReplyKeyboardRemove())

@dp.message(CollageState.waiting_for_photo_count, F.text.regexp(r"^\d{1,3}$"))
async def receive_photo_count(message: Message, state: FSMContext):
    count = int(message.text)

    if count <= 0 or count > 100:
        await message.answer("Пожалуйста, введите число от 1 до 100.")
        return

    await state.update_data(photo_count=count)

    emotions_kb = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Любые")],
            [KeyboardButton(text="Радость"), KeyboardButton(text="Грусть")],
            [KeyboardButton(text="Злость"), KeyboardButton(text="Удивление")],
            [KeyboardButton(text="Обычное"), KeyboardButton(text="Страх")]
        ],
        resize_keyboard=True,
        input_field_placeholder="Выберите эмоцию"
    )

    await state.set_state(CollageState.waiting_for_emotion)
    await message.answer("Выберите эмоцию для фильтрации (или 'Любые'):", reply_markup=emotions_kb)

@dp.message(CollageState.waiting_for_photo_count)
async def invalid_photo_count_input(message: Message, state: FSMContext):
    await message.answer("Пожалуйста, введите **число** от 1 до 100.")

@dp.message(CollageState.waiting_for_emotion)
async def receive_emotion_and_send_collage(message: Message, state: FSMContext):
    emotion_ru = message.text.strip().lower()
    EMOTION_MAP = {
        "радость": "happy",
        "грусть": "sad",
        "злость": "angry",
        "удивление": "surprise",
        "страх": "fear",
        "обычное": "neutral",
        "любые": "any"
    }

    if emotion_ru not in EMOTION_MAP:
        await message.answer("Пожалуйста, выберите эмоцию из предложенных.")
        return

    emotion_en = EMOTION_MAP[emotion_ru]
    data = await state.get_data()
    photo_count = data.get("photo_count", 5)

    session = get_session()
    try:
        await message.answer("Создаю коллаж 🌀", reply_markup=ReplyKeyboardRemove())

        query = session.query(Photo).filter(Photo.username == "@"+message.from_user.username)

        if emotion_en != "any":
            query = query.filter(Photo.emotion == emotion_en)

        photos = query.order_by(Photo.created_at.desc()).limit(photo_count).all()

        if not photos:
            await message.answer("Фото по указанным критериям не найдены 😔")
        else:
            image_bytes_list = [p.file for p in photos if p.file]
            if len(image_bytes_list) < 2:
                await message.answer("Нужно хотя бы 2 фото для коллажа.")
            else:
                collage = create_collage(image_bytes_list)
                input_file = BufferedInputFile(collage.getvalue(), filename="collage.jpg")
                await message.answer_photo(photo=input_file, caption=f"Коллаж из {len(image_bytes_list)} фото")
                
    except Exception as e:
        print(f"[!] Ошибка при создании коллажа: {e}")
        await message.answer("Произошла ошибка при создании коллажа.")
    finally:
        session.close()
        await state.clear()
        await message.answer("Что будем делать дальше?", reply_markup=main_keyboard)

def create_collage(image_bytes_list: list[bytes], coll_w: int = 3) -> BytesIO:
    images = [Image.open(BytesIO(img)).convert("RGB") for img in image_bytes_list]
    
    if not images:
        raise ValueError("нет изображений(((")
    
    _width, _height = images[0].size
    roWS = (len(images) + coll_w - 1) // coll_w
    collage_height = roWS * _height
    coll_im = Image.new("RGB", (coll_w * _width, collage_height), color=(255, 255, 255))

    for idx, img in enumerate(images):
        x = (idx % coll_w) * _width
        y = (idx // coll_w) * _height
        coll_im.paste(img, (x, y))

    buffer = BytesIO()
    coll_im.save(buffer, format="JPEG")
    buffer.seek(0)
    return buffer
# -------------------------------------------------------------------------------------------------------------------------------------------------------------  

@dp.message(F.text == "Отправить фотографию")
async def handle_send_photo_button(message: Message, state: FSMContext) -> None:
    EMOTION_MAP_o_RU = {
        "happy": "радость",
        "sad": "грусть",
        "angry": "злость",
        "surprise": "удивление",
        "fear": "страх",
        "neutral": "обычное"
        }
    
    emo = random.choice(list(EMOTION_MAP_o_RU.keys()))
    _emo = emo
    
    await state.update_data(emo_=_emo)
    printed_emo = ""
    if _emo == "neutral":
        printed_emo = "нейтральное"
    else:
        printed_emo = EMOTION_MAP_o_RU[_emo]
    await message.answer(f"Пожалуйста, отправьте фотографию с эмоцией \"{printed_emo}\"", reply_markup=ReplyKeyboardRemove()) # Удаляем клавиатуру на время отпраки фотографии
    await state.set_state(PhotoState.waiting_for_photo)

@dp.message(PhotoState.waiting_for_photo, F.photo)
async def photo_receive_handler(message: Message, state: FSMContext) -> None: # Принятие фотографии от пользователя 

    photo = message.photo[-1]
    user_data = await state.get_data()
    _emo = user_data.get('emo_')
    
    session = get_session()
    tg_user_ = message.from_user
    username_ = f"@{tg_user_.username}" if tg_user_.username else "no_username"

    try:
        filtered_photo = session.query(Photo).filter(
            Photo.file_path_telegram_id == photo.file_id,
            Photo.username == username_
        ).first()

        bot = message.bot
        file_info = await bot.get_file(photo.file_id)
        file_path_on_telegram = file_info.file_path

        if not filtered_photo:
            file_url = f"https://api.telegram.org/file/bot{bot.token}/{file_path_on_telegram}"

            async with aiohttp.ClientSession() as session_http:
                async with session_http.get(file_url) as resp:
                    if resp.status != 200:
                        await message.answer("Не удалось загрузить фото 😢")
                        return

                    file_bytes = await resp.read()
                    
                    with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp_:
                        tmp_.write(file_bytes)
                        tmp_.flush()
                        
                        from face_area_50 import is_face_larger_than_half
                        
                        if not is_face_larger_than_half(tmp_.name):
                            await message.answer("Лицо должно занимать более 50% фотографии. Попробуйте еще раз.")
                            os.remove(tmp_.name)
                            return
                    
                    try:
                        emotion_analyzer = Emotion(file_bytes)
                        emotion_analyzer.analyze()
                        if emotion_analyzer.emotion != _emo:
                            await message.answer("Фотография не соответствует указанной эмоции. Попробуйте еще раз.") 
                            return
                        new_photo = Photo(
                            username=username_,
                            file_path_telegram_id=photo.file_id,
                            file=file_bytes,
                            embedding=emotion_analyzer.embedding,
                            emotion=emotion_analyzer.emotion
                        )

                        session.add(new_photo)

                        user_record = session.query(User).filter_by(username=username_).first()

                        if user_record:
                            user_record.daily_photos_sent += 1

                        else:
                            await message.answer("Пользователь не найден в базе для обновления метрик ⚠️")

                        session.commit()
          
                        await message.answer("Фото успешно загружено ✅")

                    except Exception as e:
                        await message.answer(f"Ошибка анализа фото: {str(e)}")
                        return
        else:
            await message.answer("Это фото уже было загружено ранее ⚠️")
            
    finally:
        session.close()
        await state.clear()
        await message.answer("Что будем делать дальше?", reply_markup=main_keyboard)

@dp.message(PhotoState.waiting_for_photo)
async def wrong_input_handler(message: Message):
    await message.answer("Пожалуйста, отправьте именно фотографию.") # если пользователь отправил не фото 

# -------------------------------------------------------------------------------------------------------------------------------------------------------------

async def main() -> None:
    bot = Bot(token=TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    asyncio.create_task(daily_reset_task())  # ← фоновая задача, да-да, та самая для обнуленя счетчика в дэйли фотках
    
    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()
        

if __name__ == "__main__":
    asyncio.run(main())