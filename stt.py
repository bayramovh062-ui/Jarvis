"""
Speech-to-Text Module
Handles converting user's voice input into text.
Uses SpeechRecognition with Google's free speech recognition backend.
"""

import speech_recognition as sr


class SpeechToText:
    """
    Manages speech-to-text functionality for JARVIS.
    """
    
    def __init__(self):
        """Initialize the speech recognizer."""
        try:
            # Create a recognizer instance
            self.recognizer = sr.Recognizer()
            
            # Adjust for ambient noise (will be done dynamically)
            self.recognizer.dynamic_energy_threshold = True
            
            # Pause threshold: minimum length of silence (seconds) to consider a sentence complete.
            # Increased to 1.8s so JARVIS doesn't cut you off mid-sentence during short pauses/breaths.
            self.recognizer.pause_threshold = 1.8
            self.recognizer.non_speaking_duration = 0.8
            
            # List available microphones
            self.list_microphones()
            
            print("✓ Speech-to-text initialized (pause_threshold=1.8s)")
            
        except Exception as e:
            print(f"⚠ Could not initialize speech-to-text: {e}")
            self.recognizer = None
    
    def list_microphones(self):
        """List all available microphones for debugging."""
        try:
            mic_list = sr.Microphone.list_microphone_names()
            if mic_list:
                print("\n🎤 Available microphones:")
                for i, mic_name in enumerate(mic_list):
                    print(f"  {i}: {mic_name}")
            else:
                print("⚠ No microphones detected!")
                print("   Please check:")
                print("   1. Microphone is connected")
                print("   2. Windows Settings > Privacy > Microphone > Allow apps to access")
                print("   3. PyAudio is installed correctly")
        except Exception as e:
            print(f"⚠ Could not list microphones: {e}")
            print("   PyAudio may not be installed correctly.")
            print("   Try: pip install pyaudio")
    
    def listen(self, language: str = 'en-US', timeout: int = 5) -> str:
        """
        Listen to the microphone and return the recognized text.
        Dual-language recognition for control commands ensures commands work in any mode.
        
        Args:
            language: Language code for speech recognition ('en-US' or 'tr-TR')
            timeout: Maximum time to wait for speech (seconds)
            
        Returns:
            The recognized text, or empty string if recognition failed
        """
        if not self.recognizer:
            print("⚠ Speech recognizer not initialized")
            return ""
        
        # Standardize language code format
        lang_code = 'tr-TR' if language in ['tr', 'tr-TR', 'turkish'] else 'en-US'
        
        try:
            # Use the default microphone
            with sr.Microphone() as source:
                print(f"[STT DEBUG] Listening with language={lang_code}, pause_threshold={self.recognizer.pause_threshold}s")
                print(f"🎤 Listening ({lang_code})...")
                
                # Adjust for ambient noise
                self.recognizer.adjust_for_ambient_noise(source, duration=0.5)
                
                # Listen for audio (increased phrase_time_limit to 25s for long sentences)
                audio = self.recognizer.listen(source, timeout=timeout, phrase_time_limit=25)
                
                print("🎤 Processing...")
                
                # Primary recognition in active language
                text = self.recognizer.recognize_google(audio, language=lang_code)
                print(f"[STT DEBUG] Raw transcription result: '{text}'")
                
                # Trigger word check for control commands (word-level matching)
                words = [w.strip(".,!?:;\"'").lower() for w in text.split()]
                trigger_words = {'text', 'metin', 'voice', 'sesli', 'turkish', 'türkçe', 'english', 'ingilizce', 'exit', 'quit', 'goodbye', 'kapat', 'çıkış'}
                matched_triggers = [w for w in words if w in trigger_words]
                
                if matched_triggers:
                    print(f"💡 Recognized trigger word(s) in transcription: {matched_triggers} in '{text}'")
                    return text
                
                # If primary language is non-English and no trigger word matched yet, try secondary English STT attempt for commands
                if lang_code != 'en-US':
                    try:
                        text_en = self.recognizer.recognize_google(audio, language='en-US')
                        print(f"[STT DEBUG] Secondary English check result: '{text_en}'")
                        words_en = [w.strip(".,!?:;\"'").lower() for w in text_en.split()]
                        matched_en = [w for w in words_en if w in trigger_words]
                        if matched_en:
                            print(f"💡 Recognized English trigger word(s) in dual-language check: {matched_en} in '{text_en}'")
                            return text_en
                    except Exception:
                        pass
                
                return text
                
        except sr.WaitTimeoutError:
            # No speech detected within timeout
            print("[STT DEBUG] Exception: sr.WaitTimeoutError (no speech detected within timeout)")
            print("⚠ No speech detected (timeout)")
            return ""
            
        except sr.UnknownValueError:
            # Speech was unintelligible
            print("[STT DEBUG] Exception: sr.UnknownValueError (unintelligible audio / cutoff)")
            print("⚠ Could not understand speech")
            return ""
            
        except sr.RequestError as e:
            # Could not request results from Google
            print(f"[STT DEBUG] Exception: sr.RequestError ({e})")
            print(f"⚠ Speech recognition service error: {e}")
            print("   Check your internet connection")
            return ""
            
        except OSError as e:
            # Microphone access denied or not available
            print(f"[STT DEBUG] Exception: OSError ({e})")
            print(f"⚠ Microphone error: {e}")
            print("   Check Windows Settings > Privacy > Microphone")
            return ""
            
        except Exception as e:
            print(f"[STT DEBUG] Exception: {type(e).__name__} ({e})")
            print(f"⚠ Error listening: {e}")
            return ""
    
    def listen_with_retry(self, language: str = 'en-US', max_retries: int = 2, timeout: int = 5) -> str:
        """
        Listen with automatic retries if recognition fails.
        
        Args:
            language: Language code for speech recognition ('en-US' or 'tr-TR')
            max_retries: Maximum number of retry attempts
            timeout: Maximum time to wait for speech (seconds)
            
        Returns:
            The recognized text, or empty string if all retries failed
        """
        for attempt in range(max_retries + 1):
            text = self.listen(language=language, timeout=timeout)
            
            if text:
                return text
            
            if attempt < max_retries:
                if language in ['tr', 'tr-TR', 'turkish']:
                    print("⚠ Anlayamadım efendim, tekrar edebilir misiniz?")
                else:
                    print("⚠ I didn't catch that. Could you repeat, sir?")
        
        return ""


# Test the STT module if run directly
if __name__ == "__main__":
    stt = SpeechToText()
    print("\nSay something...")
    text = stt.listen_with_retry()
    if text:
        print(f"You said: {text}")
    else:
        print("Could not understand speech")
