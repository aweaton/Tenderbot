import os
import json

# Config file stored in %APPDATA%\Tenderbot\config.json
CONFIG_FOLDER = os.path.join(os.getenv('APPDATA', os.getcwd()), 'Tenderbot')
CONFIG_FILE   = os.path.join(CONFIG_FOLDER, 'config.json')

class Config:
    """
    Manages user-configurable settings: input_folder and db_path.
    """
    def __init__(self):
        self.input_folder: str = ''
        self.db_path: str = ''
        os.makedirs(CONFIG_FOLDER, exist_ok=True)
        self.load()

    def load(self):
        if os.path.isfile(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                self.input_folder = data.get('input_folder', '')
                self.db_path       = data.get('db_path', '')
            except (json.JSONDecodeError, IOError):
                self.input_folder = ''
                self.db_path       = ''

    def save(self):
        data = {
            'input_folder': self.input_folder,
            'db_path':       self.db_path
        }
        with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2)
