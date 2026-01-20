from aiogram.fsm.state import State, StatesGroup


class BookingStates(StatesGroup):
    name = State()
    idea = State()
    contact = State()

    picking_date = State()
    picking_time = State()

    finalizing = State()

    editing_choose_field = State()
    editing_name = State()
    editing_idea = State()
    editing_contact = State()
    editing_date = State()
    editing_time = State()
