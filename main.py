import logging

import aiohttp
from aiogram import Bot, Dispatcher, types
from aiogram.contrib.middlewares.logging import LoggingMiddleware
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, BotCommand
from aiogram.dispatcher.filters.state import State, StatesGroup
from aiogram.dispatcher import FSMContext
from aiogram.contrib.fsm_storage.memory import MemoryStorage
from database import session_scope, Shops

# API_TOKEN = '6303320574:AAH0jmg9mlJvju2zBOsqEMf0UGVOy7EOHWM'  # my
API_TOKEN = "6480873712:AAHyO72gMTcNHh0x7nJm41C8CBU3yOyjZdo"

logging.basicConfig(level=logging.INFO)

bot = Bot(token=API_TOKEN)
dp = Dispatcher(bot, storage=MemoryStorage())
dp.middleware.setup(LoggingMiddleware())


def main_keyboard(data: dict):
    main_keyboard = InlineKeyboardMarkup(row_width=2)
    source_button = InlineKeyboardButton("Выбор магазина", callback_data=f'source')
    platform_button = InlineKeyboardButton("Название рекламной площадки", callback_data=f'platform')
    shop_link = InlineKeyboardButton('Ссылка на источник', callback_data=f'link')
    main_keyboard.add(source_button,
                      InlineKeyboardButton(f"{data.get('source', '-')}", callback_data='-s'),
                      platform_button,
                      InlineKeyboardButton(f"{data.get('platform', '-')}",
                                           callback_data="-p"), shop_link,
                      InlineKeyboardButton(f"{data.get('link', '-')}", callback_data='-l'))
    if all(data.get(name) for name in ['source', 'platform', 'link']):
        main_keyboard.add(InlineKeyboardButton('Получить ссылку', callback_data='get_link'))
    return main_keyboard


class FormStates(StatesGroup):
    SELECTING_STORE = State()
    INPUTTING_PLATFORM = State()
    LINK = State()
    WB_SHOP_ID = State()
    wait_for_file = State()


@dp.message_handler(commands=['start'])
async def send_welcome(message: types.Message, state: FSMContext):
    data = await state.get_data()
    kb = main_keyboard(data)
    await message.answer("Заполните таблицу,\nчтобы получить ссылку с проставленной utm-меткой и собрать статистику",
                         reply_markup=kb)


# @dp.message_handler(commands=['stats'])
# async def stats(message: types.Message, state: FSMContext):
#     await message.answer('Отправьте файл и подпишите его')


@dp.message_handler(content_types=types.ContentTypes.DOCUMENT, state="*")
async def send_doc(message: types.Message, state: FSMContext):
    if message.caption == 'stats':
        print(message.caption)
        file_id = message.document.file_id
        file_path = await bot.get_file(file_id)
        url = bot.get_file_url(file_path.file_path)
        print(url)
        data = {
            'link': url
        }
        print(1)
        async with aiohttp.ClientSession() as session:
            print(2)
            async with session.post("http://94.124.78.52:8001/update_data", json=data) as response:
                if response.status == 200:
                    print(3)
                    await message.answer("Успех")
                elif response.status == 400:
                    print(4)
                    await message.answer('Что-то пошло не так')
    else:
        await message.answer("Неверная подпись, попробуйте ещё раз")


@dp.callback_query_handler(lambda callback_query: callback_query.data.startswith('-'), state="*")
async def process_dash_callbacks(callback_query: types.CallbackQuery, state: FSMContext):
    data = await state.get_data()
    callback_data = callback_query.data
    callback_prefix = callback_data[1]

    if callback_prefix == 's':
        await select_store(callback_query, state)
    elif callback_prefix == 'p':
        await input_platform(callback_query, state)
    elif callback_prefix == 'l':
        await input_link(callback_query, state)


@dp.callback_query_handler(lambda callback_query: callback_query.data == '-s')
async def select_store(callback_query: types.CallbackQuery, state: FSMContext):
    await FormStates.SELECTING_STORE.set()
    with session_scope() as session:
        all_shops = session.query(Shops).all()
        buttons = []
        for shop in all_shops:
            buttons.append([InlineKeyboardButton(text=shop.name, callback_data=f"store_{shop.id}")])

        # Создаем инлайн клавиатуру с кнопками
        keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)
        await bot.edit_message_reply_markup(chat_id=callback_query.message.chat.id,
                                            message_id=callback_query.message.message_id,
                                            reply_markup=keyboard)


@dp.callback_query_handler(lambda callback_query: callback_query.data.startswith('store_'),
                           state=FormStates.SELECTING_STORE)
async def process_store(callback_query: types.CallbackQuery, state: FSMContext):
    # Извлекаем идентификатор магазина из данных колбэка
    store_id = int(callback_query.data.split('_')[1])
    with session_scope() as session:
        store = session.query(Shops).filter(Shops.id == store_id).first()
        if store:
            wb_shop_ids = store.wb_shop_id
            selected_store = store.name
            await state.update_data(source=selected_store, wb_shop_id=wb_shop_ids)
            data = await state.get_data()
            kb = main_keyboard(data)
            await bot.edit_message_reply_markup(chat_id=callback_query.message.chat.id,
                                                message_id=callback_query.message.message_id,
                                                reply_markup=kb)
            await FormStates.INPUTTING_PLATFORM.set()


@dp.callback_query_handler(lambda callback_query: callback_query.data == '-p',
                           state=FormStates.INPUTTING_PLATFORM)
async def input_platform(callback_query: types.CallbackQuery, state: FSMContext):
    await FormStates.INPUTTING_PLATFORM.set()
    await state.update_data(call=callback_query)
    await bot.send_message(callback_query.message.chat.id, "Введите название рекламной площадки:")


@dp.message_handler(state=FormStates.INPUTTING_PLATFORM)
async def process_platform(message: types.Message, state: FSMContext):
    selected_platform = message.text
    await state.update_data(platform=selected_platform)
    # main_keyboard.inline_keyboard[2][1].text = selected_platform
    data = await state.get_data()
    call = data.get("call")
    kb = main_keyboard(data)
    await bot.edit_message_reply_markup(chat_id=message.chat.id,
                                        message_id=call.message.message_id,
                                        reply_markup=kb)
    for i in range(2):
        try:
            await bot.delete_message(message.chat.id, message.message_id - i)
        except:
            pass


@dp.callback_query_handler(lambda callback_query: callback_query.data == '-l',
                           state=FormStates.INPUTTING_PLATFORM)
async def input_link(callback_query: types.CallbackQuery, state: FSMContext):
    await FormStates.LINK.set()
    await state.update_data(call=callback_query)
    await bot.send_message(callback_query.message.chat.id, "Введите ссылку на источник:")


@dp.message_handler(state=FormStates.LINK)
async def process_link(message: types.Message, state: FSMContext):
    selected_link = message.text
    await state.update_data(link=selected_link)
    # main_keyboard.inline_keyboard[2][1].text = selected_platform
    data = await state.get_data()
    call = data.get("call")
    kb = main_keyboard(data)
    await bot.edit_message_reply_markup(chat_id=message.chat.id,
                                        message_id=call.message.message_id,
                                        reply_markup=kb)
    for i in range(2):
        try:
            await bot.delete_message(message.chat.id, message.message_id - i)
        except:
            pass


@dp.callback_query_handler(lambda callback_query: callback_query.data.startswith('get_link'), state="*")
async def process_dash_callbacks(callback_query: types.CallbackQuery, state: FSMContext):
    data = await state.get_data()
    wb_shop_id = data.get('wb_shop_id', 0)
    utm_source = data.get('platform', 0)
    url = data.get('link', 0)
    data = {
        "utm_source": utm_source,
        "wb_shop_id": int(wb_shop_id),
        "url": url
    }
    async with aiohttp.ClientSession() as session:
        async with session.post('http://94.124.78.52:8001/generate_link', json=data) as response:
            res = await response.json()
            utm_url = res.get('url')
            kb = main_keyboard(data)
            await callback_query.message.answer(f"Ваша рекламная ссылка:\n{utm_url}", reply_markup=kb)
            await callback_query.message.delete()
            await state.finish()


async def set_bot_menu(dp: bot):
    await bot.set_my_commands(
        commands=[
            BotCommand('start', "⭐️Запуск / перезапуск"),
        ],
        scope=types.BotCommandScopeAllPrivateChats(type='all_private_chats'),
    )


if __name__ == '__main__':
    import asyncio

    loop = asyncio.get_event_loop()
    loop.create_task(dp.start_polling())
    loop.run_forever()
