import json
import os

HISTORY_FILE = "chat_history.json"


def load_history():
    """Load saved chat history from JSON file."""
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r") as f:
                return json.load(f)
        except:
            return []
    return []


def save_message(sender, message):
    """Save a new message to chat history."""
    history = load_history()
    history.append({"sender": sender, "message": message})

    with open(HISTORY_FILE, "w") as f:
        json.dump(history, f, indent=4)


def clear_history():
    """Clear all stored history."""
    if os.path.exists(HISTORY_FILE):
        os.remove(HISTORY_FILE)
