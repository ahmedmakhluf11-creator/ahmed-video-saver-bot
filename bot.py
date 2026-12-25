
import os
import tempfile
import aiohttp

from dotenv import load_dotenv
from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters
)

load_dotenv()

TOKEN = os.getenv("BOT_TOKEN")
MAX_SIZE = 45 * 1024 * 1024

DOMAINS = [
    d.strip().lower()
    for d in os.getenv("ALLOWED_DOMAINS", "").split(",")
    if d.strip()
]


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "أهلاً بك في Ahmed Video Saver 🎬\n\n"
        "أرسل رابط فيديو مباشر من مصدر معتمد."
    )


def valid_url(url):
    from urllib.parse import urlparse

    try:
        parsed = urlparse(url)
        host = (parsed.hostname or "").lower()

        return (
            parsed.scheme == "https"
            and any(
                host == domain or host.endswith("." + domain)
                for domain in DOMAINS
            )
        )
    except Exception:
        return False


async def handle_video(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    url = update.message.text.strip()

    if not valid_url(url):
        await update.message.reply_text(
            "الرابط غير صالح أو غير معتمد."
        )
        return

    status = await update.message.reply_text(
        "جاري تجهيز الفيديو... ⏳"
    )

    path = None

    try:
        timeout = aiohttp.ClientTimeout(total=180)

        with tempfile.NamedTemporaryFile(
            suffix=".mp4", delete=False
        ) as temp:
            path = temp.name

        async with aiohttp.ClientSession(
            timeout=timeout
        ) as session:

            async with session.get(
                url,
                allow_redirects=False
            ) as response:

                if response.status != 200:
                    raise ValueError("تعذر تحميل الملف.")

                content_type = response.headers.get(
                    "Content-Type", ""
                ).split(";")[0].lower()

                if content_type not in (
                    "video/mp4",
                    "video/webm",
                    "video/quicktime"
                ):
                    raise ValueError("نوع الملف غير مدعوم.")

                total = 0

                with open(path, "wb") as file:
                    async for chunk in response.content.iter_chunked(65536):
                        total += len(chunk)

                        if total > MAX_SIZE:
                            raise ValueError(
                                "حجم الفيديو أكبر من الحد المسموح."
                            )

                        file.write(chunk)

        with open(path, "rb") as video:
            await update.message.reply_video(
                video=video,
                caption="تم تجهيز الفيديو بنجاح 🎬"
            )

        await status.delete()

    except Exception as error:
        await status.edit_text(
            f"حصلت مشكلة: {error}"
        )

    finally:
        if path and os.path.exists(path):
            os.remove(path)


def main():
    if not TOKEN:
        raise RuntimeError("BOT_TOKEN غير موجود.")

    if not DOMAINS:
        raise RuntimeError("لم يتم تحديد مصادر الفيديو.")

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))

    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            handle_video
        )
    )

    print("Ahmed Video Saver is running!")

    app.run_polling()


if __name__ == "__main__":
    main()
