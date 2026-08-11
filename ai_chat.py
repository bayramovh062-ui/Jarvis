"""
AI Chat Module - Handles conversation with Google Gemini API
This module contains the core logic for talking to the AI.
It's designed to be modular so you can easily extend it later
with speech-to-text, text-to-speech, and computer control features.
"""

import os
import sys
import json
from dotenv import load_dotenv

# Ensure Windows console handles UTF-8 symbols gracefully
if hasattr(sys.stdout, 'reconfigure'):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass
import google.generativeai as genai
from typing import List, Dict
from persona import SYSTEM_PROMPT
from tts import TextToSpeech
from stt import SpeechToText
import actions


class AIChat:
    """
    Manages conversation with Google Gemini AI.
    Keeps track of conversation history and handles API calls.
    Includes persistent memory and JARVIS persona.
    """
    
    # File where conversation history is saved
    MEMORY_FILE = "memory.json"
    
    # Candidate models ordered by preference for automatic fallback
    CANDIDATE_MODELS = [
        'gemini-3.5-flash',
        'gemini-3.5-flash-lite',
        'gemini-3.1-flash-lite',
        'gemini-3.1-flash-lite-preview',
        'gemini-3-flash-preview',
        'gemini-flash-latest',
        'gemini-flash-lite-latest',
        'gemini-2.0-flash',
        'gemini-2.0-flash-lite',
        'gemini-2.0-flash-001',
        'gemini-2.0-flash-lite-001',
        'gemma-4-31b-it',
        'gemma-4-26b-a4b-it',
        'gemini-robotics-er-2-preview',
        'gemini-robotics-er-1.6-preview'
    ]
    
    def __init__(self):
        """Initialize the AI chat by loading API key and setting up the model."""
        # Load environment variables from .env file
        load_dotenv()
        
        # Get the API key from environment variables
        api_key = os.getenv("GEMINI_API_KEY")
        
        if not api_key or api_key == "your_api_key_here":
            raise ValueError(
                "API key not found! Please add your GEMINI_API_KEY to the .env file. "
                "Copy .env.example to .env and add your actual API key."
            )
        
        # Configure the Gemini API with your key
        genai.configure(api_key=api_key)
        
        # Index of the currently active model in CANDIDATE_MODELS
        self.current_model_index = 0
        self._init_model()
        
        # Initialize app cache by scanning for installed applications
        print("✓ Scanning for installed applications...")
        actions.refresh_app_cache()
        
        # Store conversation history - this keeps context across turns
        # Each message is a dictionary with 'role' and 'parts'
        self.conversation_history: List[Dict] = []
        
        # Load previous conversation history from file if it exists
        self.load_history()
        
        print(f"✓ JARVIS initialized successfully")
        print(f"✓ Active model: {self.model_name}")
    
    def _init_model(self):
        """Initialize the Gemini model using the current candidate model with function calling."""
        self.model_name = self.CANDIDATE_MODELS[self.current_model_index]
        
        # Define function declarations for Gemini
        self.function_declarations = [
            {
                "name": "open_application",
                "description": "Open an application on Windows using dynamic discovery (scans Start Menu and Steam library). Can open any installed app or game.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "name": {
                            "type": "string",
                            "description": "Name of the application to open (e.g., 'chrome', 'notepad', 'fall guys', 'discord')"
                        }
                    },
                    "required": ["name"]
                }
            },
            {
                "name": "open_website",
                "description": "Open a URL in the default browser",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "url": {
                            "type": "string",
                            "description": "URL to open (e.g., 'youtube.com', 'https://google.com')"
                        }
                    },
                    "required": ["url"]
                }
            },
            {
                "name": "open_folder",
                "description": "Open a whitelisted folder in File Explorer (e.g., Downloads, Documents, Desktop)",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "name": {
                            "type": "string",
                            "description": "Name of the folder to open (e.g., 'downloads', 'documents', 'desktop')"
                        }
                    },
                    "required": ["name"]
                }
            },
            {
                "name": "list_apps",
                "description": "List all discovered applications and games on the system",
                "parameters": {
                    "type": "object",
                    "properties": {},
                    "required": []
                }
            },
            {
                "name": "refresh_app_cache",
                "description": "Refresh the application cache by rescanning the Start Menu and Steam library",
                "parameters": {
                    "type": "object",
                    "properties": {},
                    "required": []
                }
            },
            {
                "name": "switch_interaction_mode",
                "description": "Switch between text and voice interaction modes. Text mode uses keyboard input with silent output. Voice mode uses microphone input with spoken audio output.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "mode": {
                            "type": "string",
                            "enum": ["text", "voice"],
                            "description": "The mode to switch to: 'text' or 'voice'"
                        }
                    },
                    "required": ["mode"]
                }
            },
            {
                "name": "switch_language",
                "description": "Switch between English and Turkish language for responses and speech recognition",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "language": {
                            "type": "string",
                            "enum": ["english", "turkish"],
                            "description": "The language to switch to: 'english' or 'turkish'"
                        }
                    },
                    "required": ["language"]
                }
            },
            {
                "name": "get_ai_consensus",
                "description": "Query multiple AI APIs to get consensus on complex/important questions. Use this ONLY when the user explicitly requests it (e.g., 'double check this', 'get consensus', 'verify with other AIs'). This is slower and uses more quota, so only use when accuracy matters more than speed.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "question": {
                            "type": "string",
                            "description": "The question to get consensus on from multiple AIs"
                        }
                    },
                    "required": ["question"]
                }
            }
        ]
        
        self.model = genai.GenerativeModel(
            self.model_name,
            system_instruction=SYSTEM_PROMPT,
            tools=[
                {"function_declarations": self.function_declarations},
                {"google_search_retrieval": {}}  # Enable Google Search grounding
            ]
        )

    def send_message(self, user_message: str) -> str:
        """
        Send a message to the AI and get a response.
        Automatically falls back to alternative models if quota errors (429/404) occur.
        Handles function calling for local actions.
        
        Args:
            user_message: The text message from the user
            
        Returns:
            The AI's response as a string
        """
        # Save history state prior to this user message
        history_before_user = list(self.conversation_history)
        
        # Add user message to local history
        self.conversation_history.append({
            "role": "user",
            "parts": [user_message]
        })

        # Try sending using current and fallback models
        while self.current_model_index < len(self.CANDIDATE_MODELS):
            try:
                # Start a chat session with previous history
                chat_session = self.model.start_chat(history=history_before_user)
                
                # Send the message and get the response
                response = chat_session.send_message(user_message)
                
                # Check if Gemini wants to call a function
                # Function calls are in response.parts if present
                function_calls = []
                if hasattr(response, 'parts'):
                    for part in response.parts:
                        if hasattr(part, 'function_call') and part.function_call:
                            function_calls.append(part.function_call)
                
                if function_calls:
                    # Execute function calls
                    function_results = []
                    for function_call in function_calls:
                        function_name = function_call.name
                        function_args = dict(function_call.args) if hasattr(function_call, 'args') else {}
                        
                        print(f"[ACTION] Calling {function_name} with args: {function_args}")
                        
                        # Execute the corresponding function
                        if function_name == "open_application":
                            result = actions.open_application(function_args.get("name", ""))
                        elif function_name == "open_website":
                            result = actions.open_website(function_args.get("url", ""))
                        elif function_name == "open_folder":
                            result = actions.open_folder(function_args.get("name", ""))
                        elif function_name == "list_apps":
                            result = actions.list_apps()
                        elif function_name == "refresh_app_cache":
                            result = actions.refresh_app_cache()
                        elif function_name == "switch_interaction_mode":
                            result = actions.switch_interaction_mode(function_args.get("mode", ""))
                        elif function_name == "switch_language":
                            result = actions.switch_language(function_args.get("language", ""))
                        elif function_name == "get_ai_consensus":
                            result = actions.get_ai_consensus(function_args.get("question", ""))
                        else:
                            result = f"Unknown function: {function_name}"
                        
                        print(f"[ACTION] Result: {result}")
                        # Send result as a simple text message
                        function_results.append(f"Function {function_name} returned: {result}")
                    
                    # Send function results back to Gemini as a combined message
                    combined_result = "\n".join(function_results)
                    response = chat_session.send_message(combined_result)
                
                # Add AI response to conversation history
                self.conversation_history.append({
                    "role": "model",
                    "parts": [response.text]
                })
                
                # Save conversation history to file after each exchange
                self.save_history()
                
                return response.text
                
            except Exception as e:
                err_str = str(e)
                err_lower = err_str.lower()
                
                # Check if error is quota exceeded (429) or model unavailable/not found (404)
                is_quota_or_availability_error = (
                    "429" in err_str or 
                    "quota" in err_lower or 
                    "404" in err_str or 
                    "not found" in err_lower or 
                    "limit" in err_lower
                )
                
                if is_quota_or_availability_error:
                    prev_model = self.model_name
                    if self.current_model_index + 1 < len(self.CANDIDATE_MODELS):
                        self.current_model_index += 1
                        self._init_model()
                        print(f"⚠ {prev_model} quota/availability limit reached. Switching to {self.model_name}...")
                        continue
                    else:
                        # All models exhausted
                        self.conversation_history.pop()  # Remove unsent user message
                        print("❌ All available free-tier models have reached their quota limits for today.")
                        return "Error: All available free models have reached their daily quota limits for today. Please try again tomorrow or upgrade your API key."
                else:
                    # Non-quota error (e.g. API key error, network issue)
                    self.conversation_history.pop()
                    print(f"⚠ Error communicating with AI ({self.model_name}): {err_str}")
                    if "api key" in err_lower:
                        return "Error: Your API key appears to be invalid. Please check your .env file."
                    elif "network" in err_lower or "connection" in err_lower:
                        return "Error: Network issue. Please check your internet connection."
                    else:
                        return f"Error: {err_str}"
    
    def clear_history(self):
        """Clear the conversation history. Useful for starting fresh."""
        self.conversation_history = []
        print("✓ Conversation history cleared")
    
    def get_history_length(self) -> int:
        """Return the number of messages in the conversation history."""
        return len(self.conversation_history)
    
    def load_history(self):
        """Load conversation history from the memory file."""
        try:
            if os.path.exists(self.MEMORY_FILE):
                with open(self.MEMORY_FILE, 'r', encoding='utf-8') as f:
                    self.conversation_history = json.load(f)
                print(f"✓ Loaded {len(self.conversation_history)} messages from memory")
            else:
                print("✓ No previous conversation history found")
        except Exception as e:
            print(f"⚠ Could not load conversation history: {e}")
            self.conversation_history = []
    
    def save_history(self):
        """Save conversation history to the memory file."""
        try:
            with open(self.MEMORY_FILE, 'w', encoding='utf-8') as f:
                json.dump(self.conversation_history, f, indent=2)
        except Exception as e:
            print(f"⚠ Could not save conversation history: {e}")


def main_conversation_loop():
    """
    Main conversation loop that runs in the terminal.
    Supports both text and voice modes.
    All control commands are handled through Gemini function calling.
    """
    from state import state
    
    print("=" * 50)
    print("   JARVIS - Personal AI Assistant")
    print("   Type 'exit' or 'quit' to stop")
    print("   Ask me to switch to voice mode, text mode, Turkish, or English")
    print("=" * 50)
    print()
    
    try:
        # Initialize the AI chat
        ai_chat = AIChat()
        
        # Initialize voice modules
        tts = TextToSpeech()
        stt = SpeechToText()
        
        # Initial state print
        print("💬 Starting in TEXT mode (silent)")
        print(f"[STATE] interaction_mode={state.interaction_mode}, language={state.language}")
        print()
        
        # Main conversation loop
        while True:
            # Get user input based on interaction_mode from shared state
            if state.interaction_mode == "voice":
                # Voice input mode: listen through microphone using current language
                stt_lang = 'tr-TR' if state.language == 'tr' else 'en-US'
                user_input = stt.listen_with_retry(language=stt_lang, max_retries=2)
                
                if user_input:
                    print(f"You (voice): {user_input}")
                else:
                    # If speech recognition failed, offer to switch to text mode
                    print("⚠ Could not understand speech")
                    switch = input("Switch to text mode? (y/n): ").strip().lower()
                    if switch == 'y':
                        state.interaction_mode = "text"
                        print("💬 Switched to TEXT mode")
                        continue
            else:
                # Text input mode: type input from keyboard
                user_input = input("You: ").strip()
            
            # Check if user wants to exit
            if user_input.lower() in ['exit', 'quit', 'goodbye', 'shut down']:
                print("Goodbye, sir! 👋")
                if state.interaction_mode == "voice" and tts.voice_id:
                    tts.speak("Goodbye, sir.", language=state.language)
                break
            
            # Skip empty messages
            if not user_input:
                continue
            
            # Prepare message hint if language was explicitly set
            prompt_to_send = user_input
            if state.language == "en" and not user_input.startswith("[Please respond in English"):
                prompt_to_send = f"{user_input}\n[Note: Please respond in English, sir.]"
            elif state.language == "tr" and not user_input.startswith("[Lütfen Türkçe"):
                prompt_to_send = f"{user_input}\n[Note: Lütfen Türkçe yanıt veriniz, efendim.]"

            # Send message to AI and get response
            print("JARVIS: ", end="", flush=True)
            ai_response = ai_chat.send_message(prompt_to_send)
            print(ai_response)
            print()
            
            # Speak response ONLY if interaction_mode is "voice"
            if state.interaction_mode == "voice" and tts.voice_id:
                tts.speak(ai_response, language=state.language)
            
    except ValueError as e:
        # This catches the API key error from __init__
        print(f"\n❌ Configuration Error: {e}")
        print("\nTo fix this:")
        print("1. Go to https://makersuite.google.com/app/apikey")
        print("2. Create an API key")
        print("3. Copy .env.example to .env")
        print("4. Replace 'your_api_key_here' with your actual API key")
        
    except KeyboardInterrupt:
        # Handle Ctrl+C gracefully
        print("\n\nGoodbye, sir! 👋")
        
    except Exception as e:
        # Catch any other unexpected errors
        print(f"\n❌ Unexpected error: {e}")


if __name__ == "__main__":
    # This allows running this module directly for testing
    main_conversation_loop()
