import os
from dotenv import load_dotenv

load_dotenv()

# Discord OAuth2
DISCORD_CLIENT_ID = os.getenv('DISCORD_CLIENT_ID')
DISCORD_CLIENT_SECRET = os.getenv('DISCORD_CLIENT_SECRET')
DISCORD_TOKEN = os.getenv('DISCORD_TOKEN')
DISCORD_REDIRECT_URI = os.getenv('DISCORD_REDIRECT_URI', 'http://localhost:5000/callback')

# Flask
FLASK_SECRET_KEY = os.getenv('FLASK_SECRET_KEY', 'your_secret_key_12345')
FLASK_HOST = "127.0.0.1"
FLASK_PORT = 5000

# Database
DATABASE_NAME = "bot_data.db"

# Bot
BOT_NAME = "MY BOT"
BOT_PREFIX = "!"
