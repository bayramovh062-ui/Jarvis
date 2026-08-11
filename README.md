# Jarvis AI Assistant - Stage 1

A simple terminal-based chatbot that connects to Google Gemini API.

## Project Structure

- `main.py` - Entry point (run this file to start the chatbot)
- `ai_chat.py` - Core AI conversation logic (modular, easy to extend)
- `requirements.txt` - Python dependencies
- `.env.example` - Template for environment variables
- `.env` - Your actual API key (create this from .env.example)

## Setup Instructions

### Step 1: Install Dependencies

Open PowerShell in the `c:\huseyn\Jarvis` directory and run:

```powershell
pip install -r requirements.txt
```

### Step 2: Get Your Google Gemini API Key

1. Go to https://makersuite.google.com/app/apikey
2. Sign in with your Google account
3. Click "Create API Key"
4. Copy the API key (it looks like: `AIzaSy...`)

### Step 3: Create Your .env File

1. Copy the example file:
   ```powershell
   copy .env.example .env
   ```

2. Open `.env` in a text editor (Notepad, VS Code, etc.)
3. Replace `your_api_key_here` with your actual API key

Your `.env` file should look like:
```
GEMINI_API_KEY=AIzaSyYourActualApiKeyHere
```

### Step 4: Run the Chatbot

```powershell
python main.py
```

## Usage

- Type your message and press Enter
- The AI will respond
- Type `exit` or `quit` to stop the program
- Press Ctrl+C to force quit

## Features

- ✓ Conversation history (AI remembers context)
- ✓ Error handling (network issues, invalid API key)
- ✓ Modular design (easy to extend with speech features)
- ✓ Secure API key storage (never hardcoded)

## Next Steps (Future Stages)

- Stage 2: Add speech recognition (speech-to-text)
- Stage 3: Add text-to-speech (AI speaks back)
- Stage 4: Add computer control capabilities
