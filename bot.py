import asyncio
import os

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandObject, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    FSInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    Message,
    ReplyKeyboardMarkup,
)
from dotenv import load_dotenv

import db
from qr import make_qr

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
if not BOT_TOKEN:
    raise RuntimeError("В файле .env нет BOT_TOKEN")

bot = Bot(BOT_TOKEN)
dp = Dispatcher()


class RegisterDevice(StatesGroup):
    name = State()
    model = State()
    serial_number = State()
    location = State()
    employee = State()


class EditDevice(StatesGroup):
    location = State()
    name = State()
    model = State()
    serial_number = State()
    employee = State()


def main_menu():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Зарегистрировать устройство")],
            [KeyboardButton(text="Список техники")],
        ],
        resize_keyboard=True,
    )


def employees_keyboard(prefix):
    buttons = [
        [InlineKeyboardButton(text=employee["name"], callback_data=f"{prefix}:{employee['id']}")]
        for employee in db.list_employees()
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def device_keyboard(inventory_number):
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Изменить местоположение", callback_data=f"edit_location:{inventory_number}")],
            [InlineKeyboardButton(text="Изменить название", callback_data=f"edit_name:{inventory_number}")],
            [InlineKeyboardButton(text="Изменить модель", callback_data=f"edit_model:{inventory_number}")],
            [InlineKeyboardButton(text="Изменить серийный номер", callback_data=f"edit_serial:{inventory_number}")],
            [InlineKeyboardButton(text="Изменить ответственного", callback_data=f"edit_employee:{inventory_number}")],
            [InlineKeyboardButton(text="Показать QR", callback_data=f"show_qr:{inventory_number}")],
            [InlineKeyboardButton(text="Список техники", callback_data="device_list")],
        ]
    )


def devices_keyboard():
    buttons = [
        [
            InlineKeyboardButton(
                text=f"{device['inventory_number']} — {device['name']}, каб. {device['location']}",
                callback_data=f"open:{device['inventory_number']}",
            )
        ]
        for device in db.list_devices()
    ]
    if not buttons:
        buttons = [[InlineKeyboardButton(text="Список пуст", callback_data="noop")]]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def format_card(device):
    return (
        f"Карточка устройства\n"
        f"Инвентарный номер: {device['inventory_number']}\n"
        f"Название: {device['name']}\n"
        f"Модель: {device['model']}\n"
        f"Серийный номер: {device['serial_number']}\n"
        f"Местоположение: кабинет {device['location']}\n"
        f"Ответственный: {device['employee_name']}"
    )


async def send_device_card(message: Message, inventory_number: str):
    device = db.get_device(inventory_number)
    if not device:
        await message.answer("Устройство не найдено.", reply_markup=main_menu())
        return
    await message.answer(format_card(device), reply_markup=device_keyboard(inventory_number))


@dp.message(CommandStart())
async def start_handler(message: Message, command: CommandObject, state: FSMContext):
    await state.clear()
    db.init_db()
    if command.args:
        await send_device_card(message, command.args.strip())
        return
    await message.answer(
        "Бот учёта техники.\n"
        "Можно зарегистрировать устройство, открыть список или карточку по QR-коду.",
        reply_markup=main_menu(),
    )


@dp.message(F.text == "Зарегистрировать устройство")
async def register_start(message: Message, state: FSMContext):
    await state.set_state(RegisterDevice.name)
    await message.answer("Введите название устройства. Например: Ноутбук")


@dp.message(RegisterDevice.name)
async def register_name(message: Message, state: FSMContext):
    await state.update_data(name=message.text.strip())
    await state.set_state(RegisterDevice.model)
    await message.answer("Введите модель. Например: Lenovo ThinkPad E14")


@dp.message(RegisterDevice.model)
async def register_model(message: Message, state: FSMContext):
    await state.update_data(model=message.text.strip())
    await state.set_state(RegisterDevice.serial_number)
    await message.answer("Введите серийный номер.")


@dp.message(RegisterDevice.serial_number)
async def register_serial(message: Message, state: FSMContext):
    await state.update_data(serial_number=message.text.strip())
    await state.set_state(RegisterDevice.location)
    await message.answer("Введите местоположение. Например: 305")


@dp.message(RegisterDevice.location)
async def register_location(message: Message, state: FSMContext):
    await state.update_data(location=message.text.strip())
    await state.set_state(RegisterDevice.employee)
    await message.answer(
        "Выберите ответственного сотрудника:",
        reply_markup=employees_keyboard("reg_employee"),
    )


@dp.callback_query(RegisterDevice.employee, F.data.startswith("reg_employee:"))
async def register_employee(callback: CallbackQuery, state: FSMContext):
    employee_id = int(callback.data.split(":")[1])
    data = await state.get_data()
    device = db.create_device(
        name=data["name"],
        model=data["model"],
        serial_number=data["serial_number"],
        location=data["location"],
        employee_id=employee_id,
    )
    await state.clear()
    qr_path, link = make_qr(device["inventory_number"])
    await callback.message.answer(format_card(device), reply_markup=device_keyboard(device["inventory_number"]))
    await callback.message.answer_photo(
        FSInputFile(qr_path),
        caption=f"QR-код устройства {device['inventory_number']}\n{link}",
    )
    await callback.answer()


@dp.message(F.text == "Список техники")
async def show_list_message(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Список техники:", reply_markup=devices_keyboard())


@dp.callback_query(F.data == "device_list")
async def show_list_callback(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.answer("Список техники:", reply_markup=devices_keyboard())
    await callback.answer()


@dp.callback_query(F.data.startswith("open:"))
async def open_device(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    inventory_number = callback.data.split(":")[1]
    device = db.get_device(inventory_number)
    if not device:
        await callback.message.answer("Устройство не найдено.")
    else:
        await callback.message.answer(
            format_card(device),
            reply_markup=device_keyboard(inventory_number),
        )
    await callback.answer()


@dp.callback_query(F.data.startswith("show_qr:"))
async def show_qr(callback: CallbackQuery):
    inventory_number = callback.data.split(":")[1]
    device = db.get_device(inventory_number)
    if not device:
        await callback.message.answer("Устройство не найдено.")
        await callback.answer()
        return
    qr_path, link = make_qr(inventory_number)
    await callback.message.answer_photo(
        FSInputFile(qr_path),
        caption=f"QR-код устройства {inventory_number}\n{link}",
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("edit_location:"))
async def edit_location_start(callback: CallbackQuery, state: FSMContext):
    inventory_number = callback.data.split(":")[1]
    await state.set_state(EditDevice.location)
    await state.update_data(inventory_number=inventory_number)
    await callback.message.answer("Введите новый номер кабинета.")
    await callback.answer()


@dp.message(EditDevice.location)
async def edit_location_save(message: Message, state: FSMContext):
    data = await state.get_data()
    device = db.update_device_location(data["inventory_number"], message.text.strip())
    await state.clear()
    await message.answer("Местоположение обновлено.")
    await message.answer(format_card(device), reply_markup=device_keyboard(device["inventory_number"]))


@dp.callback_query(F.data.startswith("edit_name:"))
async def edit_name_start(callback: CallbackQuery, state: FSMContext):
    inventory_number = callback.data.split(":")[1]
    await state.set_state(EditDevice.name)
    await state.update_data(inventory_number=inventory_number)
    await callback.message.answer("Введите новое название.")
    await callback.answer()


@dp.message(EditDevice.name)
async def edit_name_save(message: Message, state: FSMContext):
    data = await state.get_data()
    device = db.update_device_field(data["inventory_number"], "name", message.text.strip())
    await state.clear()
    await message.answer(format_card(device), reply_markup=device_keyboard(device["inventory_number"]))


@dp.callback_query(F.data.startswith("edit_model:"))
async def edit_model_start(callback: CallbackQuery, state: FSMContext):
    inventory_number = callback.data.split(":")[1]
    await state.set_state(EditDevice.model)
    await state.update_data(inventory_number=inventory_number)
    await callback.message.answer("Введите новую модель.")
    await callback.answer()


@dp.message(EditDevice.model)
async def edit_model_save(message: Message, state: FSMContext):
    data = await state.get_data()
    device = db.update_device_field(data["inventory_number"], "model", message.text.strip())
    await state.clear()
    await message.answer(format_card(device), reply_markup=device_keyboard(device["inventory_number"]))


@dp.callback_query(F.data.startswith("edit_serial:"))
async def edit_serial_start(callback: CallbackQuery, state: FSMContext):
    inventory_number = callback.data.split(":")[1]
    await state.set_state(EditDevice.serial_number)
    await state.update_data(inventory_number=inventory_number)
    await callback.message.answer("Введите новый серийный номер.")
    await callback.answer()


@dp.message(EditDevice.serial_number)
async def edit_serial_save(message: Message, state: FSMContext):
    data = await state.get_data()
    device = db.update_device_field(data["inventory_number"], "serial_number", message.text.strip())
    await state.clear()
    await message.answer(format_card(device), reply_markup=device_keyboard(device["inventory_number"]))


@dp.callback_query(F.data.startswith("edit_employee:"))
async def edit_employee_start(callback: CallbackQuery, state: FSMContext):
    inventory_number = callback.data.split(":")[1]
    await state.set_state(EditDevice.employee)
    await state.update_data(inventory_number=inventory_number)
    await callback.message.answer(
        "Выберите нового ответственного:",
        reply_markup=employees_keyboard("save_employee"),
    )
    await callback.answer()


@dp.callback_query(EditDevice.employee, F.data.startswith("save_employee:"))
async def edit_employee_save(callback: CallbackQuery, state: FSMContext):
    employee_id = int(callback.data.split(":")[1])
    data = await state.get_data()
    device = db.update_device_field(data["inventory_number"], "employee_id", employee_id)
    await state.clear()
    await callback.message.answer(format_card(device), reply_markup=device_keyboard(device["inventory_number"]))
    await callback.answer()


@dp.callback_query(F.data == "noop")
async def noop(callback: CallbackQuery):
    await callback.answer()


async def main():
    db.init_db()
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
