"""Private Vercel service behind the Next.js site gate."""

from app.main import create_app

app = create_app(hosted=True)
