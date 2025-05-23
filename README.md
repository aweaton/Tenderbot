# Tenderbot

## Overview

Tenderbot is an email classification tool that uses OpenAI's ChatGPT to analyze `.eml` files and determine if they require action. It's configured for tendering website emails but can be customized for any use case.

## Features

- **Recursive Parsing**: Scans a directory of `.eml` files and extracts plain-text bodies.
- **AI Classification**: Sends email content to OpenAI with a customizable prompt, returning a JSON response (`decision`, `reasons`, `confidence`).
- **Persistence**: Stores parsed emails and classification results in SQLite, with automatic table migrations.
- **Graphical Interface**: PySide6 GUI for selecting folders, processing emails, filtering results, viewing details, and exporting positive matches to Excel.
- **Command-Line Interface**: `main.py` for headless processing and integration into automated workflows.

## Prerequisites

- **Python & Conda**: Python 3.10+ in a Conda environment.
- **OpenAI API Key**: Required for classification. Provide via a `.env` file.

## Installation

1. **Clone the repository**  
   ```bash
   git clone https://github.com/RPM-Aerial-Services/Tenderbot.git
   cd Tenderbot
   ```

2. **Create your `.env` file**  
   In the project root, create a file named `.env` with your OpenAI API key:
   ```
   OPENAI_API_KEY=sk-...
   ```

3. **Setup the Conda environment**  
   Recreate the environment from the provided YAML:
   ```bash
   conda env create -f environment.yml
   conda activate tenderbot_env
   ```

## Configuration

- **Environment Variables**: Loaded automatically from `.env`.  
- **Prompt Customization**: Edit the system/user prompt at the top of `classifier.py` to tailor how emails are evaluated.
- **Confidence Threshold**: Adjust the minimum confidence in `classifier.py` (default is `0.5`).

## Usage

### GUI

```bash
python gui.py
```

1. Select your folder of `.eml` files.  
2. Choose or create an SQLite database file.  
3. Click **Process All New** to parse and classify.  
4. Filter results by date, confidence, or decision.  
5. View email bodies and AI “reasons.”  
6. Export positive matches to Excel.

### Command-Line

```bash
python main.py
```

- Follow the prompts to specify the EML folder and database.  
- The script processes new emails and then exits.

## Customization & Development

- **Prompts**: Modify the prompt template in `classifier.py`.  
- **Database Schema**: `db.py` auto-migrates; extend columns as needed.  
- **UI Tweaks**: Edit `gui.py` for custom GUI behavior.  
