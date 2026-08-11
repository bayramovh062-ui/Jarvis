import pyttsx3

print("Checking installed TTS voices...\n")

engine = pyttsx3.init()
voices = engine.getProperty('voices')

print(f"Found {len(voices)} voices:\n")

for i, voice in enumerate(voices):
    print(f"{i}: {voice.name}")
    print(f"   ID: {voice.id}")
    print(f"   Languages: {voice.languages if hasattr(voice, 'languages') else 'N/A'}")
    print(f"   Gender: {voice.gender if hasattr(voice, 'gender') else 'N/A'}")
    print(f"   Age: {voice.age if hasattr(voice, 'age') else 'N/A'}")
    print()

engine.stop()
