import os

from dotenv import load_dotenv

load_dotenv()

LINE_CHANNEL_SECRET = os.getenv("LINE_CHANNEL_SECRET", "")

# Read per spec, but intentionally unused: this bot never calls the LINE
# Messaging API, so no code path exists that could send a reply.
LINE_CHANNEL_ACCESS_TOKEN = os.getenv("LINE_CHANNEL_ACCESS_TOKEN", "")

LOG_FILE_PATH = os.getenv("LOG_FILE_PATH", "messages_log.xlsx")
