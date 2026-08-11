import edge_tts

print("Checking edge-tts available voices...\n")

async def list_voices():
    voices = await edge_tts.list_voices()
    
    # Filter for relevant languages
    target_languages = ['en', 'tr', 'az']
    relevant_voices = []
    
    for voice in voices:
        if voice['Locale'].startswith(tuple(target_languages)):
            relevant_voices.append(voice)
    
    print(f"Found {len(relevant_voices)} relevant voices:\n")
    
    for voice in relevant_voices:
        print(f"Name: {voice['Name']}")
        print(f"Locale: {voice['Locale']}")
        print(f"Gender: {voice['Gender']}")
        print(f"Description: {voice.get('Description', 'N/A')}")
        print()

import asyncio
asyncio.run(list_voices())
