# turnibot2

Xodimlar rasmini yig'uvchi Telegram bot.

- `/add`: passport seriyasini so'raydi va FC bazasidan qidiradi. Topilsa rasmni qabul qiladi, adminlarga yuboradi va o'z bazasiga yozadi.
- `/report` (faqat `ADMINS`): FC bazasidagi faol xodimlardan rasm topshirmaganlarini bo'limlar bo'yicha PDF qilib qaytaradi.

## Sozlamalar (`.env`)

| O'zgaruvchi | Ma'nosi |
| --- | --- |
| `BOT_TOKEN` | @BotFather bergan token |
| `ADMINS` | Adminlarning Telegram ID'lari, vergul bilan |
| `FC_DB_PATH` | FC backend `db.sqlite3` fayliga yo'l (faqat o'qiladi) |
| `DB_PATH` | Botning o'z bazasi, standart `bot.db` |

Passport seriyasi FC'dagi `employees_employee.handle` ustunidan olinadi. Katta-kichik harf, bo'sh joy va chiziqcha farq qilmaydi.

## Ishga tushirish

```bash
cp .env.example .env   # qiymatlarni to'ldiring
uv run main.py
```

## Deploy (Ubuntu/Debian server)

```bash
git clone https://github.com/alisher-abdimuminov/turnibot_2.git
cd turnibot_2
./deploy.sh          # BOT_TOKEN, ADMINS va FC_DB_PATH ni so'raydi
```

Yangilash uchun ham `./deploy.sh`. Botni ishga tushirgan foydalanuvchi FC bazasini o'qiy olishi kerak.

Loglar: `journalctl -u turnibot2 -f`
