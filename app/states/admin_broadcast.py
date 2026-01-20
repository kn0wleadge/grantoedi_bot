from aiogram.fsm.state import State, StatesGroup


class AdminBroadcastStates(StatesGroup):
    composing = State()        # админ присылает сообщения
    preview = State()          # показ информации/кнопок
    picking_date = State()     # календарь
    picking_time = State()     # ввод времени текстом
