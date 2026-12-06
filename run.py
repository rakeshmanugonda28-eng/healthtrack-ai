"""Entry point: python run.py"""

import os

from app import create_app

flask_app = create_app()

if __name__ == "__main__":
    # Debug mode (which exposes an interactive debugger) is opt-in only.
    flask_app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
