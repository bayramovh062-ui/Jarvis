"""
Text-to-Speech Module using Edge-TTS
Handles converting JARVIS's text responses into spoken audio using Microsoft Edge Neural Voices.
Auto-detects English vs Turkish to pick the appropriate natural neural voice.
Includes pyttsx3 fallback for offline usage.
"""

import os
import sys
import asyncio
import tempfile
import time
import edge_tts
import pygame

# Suppress Pygame welcome message
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = "1"

# Ensure Windows console handles UTF-8 symbols gracefully
if hasattr(sys.stdout, 'reconfigure'):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

# Import pyttsx3 as fallback
try:
    import pyttsx3
    PYTTSX3_AVAILABLE = True
except ImportError:
    PYTTSX3_AVAILABLE = False


import threading
import struct

try:
    import pyaudio
    PYAUDIO_AVAILABLE = True
except ImportError:
    PYAUDIO_AVAILABLE = False


def _get_rms(chunk):
    """Calculate Root Mean Square volume of 16-bit audio bytes."""
    count = len(chunk) // 2
    if count == 0:
        return 0
    try:
        shorts = struct.unpack(f"{count}h", chunk)
        sum_squares = sum(s * s for s in shorts)
        return int((sum_squares / count) ** 0.5)
    except Exception:
        return 0


class TextToSpeech:
    """
    Manages text-to-speech functionality for JARVIS using Edge-TTS.
    """
    
    # High quality neural voices
    VOICE_EN = "en-GB-RyanNeural"   # Classic British male JARVIS voice
    VOICE_TR = "tr-TR-AhmetNeural"  # Natural Turkish male voice
    
    def __init__(self):
        """Initialize TTS engine and audio mixer."""
        self.edge_available = True
        self.voice_id = "edge-tts"  # Non-None flag so ai_chat recognizes TTS as active
        self.stop_playback = threading.Event()
        
        try:
            pygame.mixer.init()
            print("✓ Edge-TTS initialized (English: Ryan, Turkish: Ahmet)")
        except Exception as e:
            print(f"⚠ Pygame mixer init warning: {e}")
            
    def _detect_language(self, text: str) -> str:
        """
        Auto-detect if text is primarily Turkish or English.
        
        Args:
            text: Input string
            
        Returns:
            Language code ('tr' or 'en')
        """
        # Turkish specific characters
        tr_chars = set("çğışöüÇĞİŞÖÜ")
        if any(c in tr_chars for c in text):
            return "tr"
        
        # Common Turkish words
        tr_words = {"efendim", "merhaba", "evet", "hayır", "nasıl", "ben", "sen", "bir", "ve", "tamam", "selam", "bay", "hüseyin"}
        words = set(text.lower().split())
        if words.intersection(tr_words):
            return "tr"
            
        return "en"

    async def _generate_audio_edge(self, text: str, voice: str, output_path: str):
        """Generate MP3 audio file using edge-tts."""
        communicate = edge_tts.Communicate(text, voice)
        await communicate.save(output_path)

    def _monitor_barge_in(self, threshold: int = 4000):
        """Monitor microphone in background thread during playback to detect user interruption (barge-in)."""
        if not PYAUDIO_AVAILABLE:
            return

        try:
            p = pyaudio.PyAudio()
            stream = p.open(
                format=pyaudio.paInt16,
                channels=1,
                rate=16000,
                input=True,
                frames_per_buffer=1024
            )

            # Skip initial frames to avoid false triggers
            for _ in range(3):
                if self.stop_playback.is_set():
                    break
                stream.read(1024, exception_on_overflow=False)

            while pygame.mixer.music.get_busy() and not self.stop_playback.is_set():
                try:
                    data = stream.read(1024, exception_on_overflow=False)
                    rms = _get_rms(data)
                    # Voice activity threshold
                    if rms > threshold:
                        print("\n⚡ [Barge-in] User speech detected! Stopping JARVIS speech...")
                        pygame.mixer.music.stop()
                        self.stop_playback.set()
                        break
                except Exception:
                    break

            stream.stop_stream()
            stream.close()
            p.terminate()
        except Exception:
            pass

    def speak(self, text: str, language: str = None, enable_barge_in: bool = True):
        """
        Speak the given text out loud using Edge-TTS with language selection.
        Falls back to pyttsx3 if offline or if edge-tts fails.
        
        Args:
            text: The text to speak
            language: Explicit language code ('en' or 'tr'), or None for auto-detect
            enable_barge_in: Whether to allow user interruption via microphone
        """
        if not text or not text.strip():
            return

        self.stop_playback.clear()

        # Determine language and voice
        lang = language if language in ['tr', 'en'] else self._detect_language(text)
        voice = self.VOICE_TR if lang == "tr" else self.VOICE_EN
        print(f"[TTS] Speaking ({lang.upper()} - {voice}): {text[:50]}...")

        # Try Edge-TTS first
        if self.edge_available:
            try:
                # Create a temporary MP3 file
                temp_dir = tempfile.gettempdir()
                temp_file = os.path.join(temp_dir, f"jarvis_tts_{int(time.time()*1000)}.mp3")
                
                # Generate audio asynchronously
                asyncio.run(self._generate_audio_edge(text, voice, temp_file))
                
                # Play audio using pygame
                pygame.mixer.music.load(temp_file)
                pygame.mixer.music.play()
                
                # Launch background thread to monitor microphone for user interruption
                if enable_barge_in and PYAUDIO_AVAILABLE:
                    monitor_thread = threading.Thread(target=self._monitor_barge_in, daemon=True)
                    monitor_thread.start()

                # Wait for playback to complete or interruption signal
                while pygame.mixer.music.get_busy() and not self.stop_playback.is_set():
                    time.sleep(0.05)
                
                # Unload music so file can be deleted safely
                pygame.mixer.music.unload()
                
                # Remove temporary file
                try:
                    os.remove(temp_file)
                except Exception:
                    pass
                
                if self.stop_playback.is_set():
                    print("[TTS] Interrupted by user")
                else:
                    print("[TTS] Finished speaking")
                return

            except Exception as e:
                print(f"⚠ Edge-TTS error, falling back to pyttsx3: {e}")
                self.edge_available = False

        # Fallback to pyttsx3
        if PYTTSX3_AVAILABLE:
            try:
                engine = pyttsx3.init()
                engine.setProperty('rate', 160)
                engine.say(text)
                engine.runAndWait()
                engine.stop()
                del engine
                print("[TTS] Finished speaking (pyttsx3 fallback)")
            except Exception as fallback_err:
                print(f"⚠ Offline TTS failed: {fallback_err}")
        else:
            print(f"[TTS Audio output unavailable: {text}]")


if __name__ == "__main__":
    tts = TextToSpeech()
    print("\n--- English Test ---")
    tts.speak("Hello sir. JARVIS is online with neural speech synthesis.")
    print("\n--- Turkish Test ---")
    tts.speak("Merhaba efendim. Türkçe seslendirme protokolü başarıyla çalışıyor.")
