import asyncio
# Импорт core (dp, bot) и регистрацию обработчиков
from bot import core  # noqa: F401
import bot.handlers 


async def main():

    await core.dp.start_polling(core.bot)

if __name__ == "__main__":
    asyncio.run(main())
