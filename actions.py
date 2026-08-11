"""
Local Actions Module
Contains safe, whitelisted functions that JARVIS can execute on the local Windows system.
These are registered with Gemini's function calling for controlled local automation.
"""

import os
import subprocess
import shutil
from pathlib import Path
from difflib import get_close_matches
from state import state
import requests
import json


# Global cache for discovered applications
DISCOVERED_APPS = {}  # name -> path
DISCOVERED_GAMES = {}  # name -> path


def scan_start_menu():
    """
    Scan Windows Start Menu shortcuts to discover installed applications.
    Returns a dict mapping app names to their .lnk file paths.
    """
    apps = {}
    
    # Start Menu paths
    start_menu_paths = [
        r"C:\ProgramData\Microsoft\Windows\Start Menu\Programs",
        os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs")
    ]
    
    for start_menu in start_menu_paths:
        if not os.path.exists(start_menu):
            continue
            
        try:
            for root, dirs, files in os.walk(start_menu):
                for file in files:
                    if file.lower().endswith(".lnk"):
                        lnk_path = os.path.join(root, file)
                        # Use the filename without .lnk as the app name
                        app_name = file[:-4]  # Remove .lnk
                        apps[app_name] = lnk_path
        except Exception as e:
            print(f"[SCAN] Warning scanning {start_menu}: {e}")
    
    return apps


def scan_steam_manifests():
    """
    Scan Steam appmanifest_*.acf files to discover installed games with their app IDs.
    Returns a dict mapping game names to steam://rungameid/{appid} launch URLs.
    """
    games = {}
    
    # Common Steam installation paths
    steam_paths = [
        r"C:\Program Files (x86)\Steam",
        r"C:\Program Files\Steam",
        os.path.join(os.environ.get("PROGRAMFILES(X86)", ""), "Steam"),
        os.path.join(os.environ.get("PROGRAMFILES", ""), "Steam")
    ]
    
    for steam_path in steam_paths:
        if not os.path.exists(steam_path):
            continue
            
        steamapps = os.path.join(steam_path, "steamapps")
        if not os.path.exists(steamapps):
            continue
            
        try:
            for file in os.listdir(steamapps):
                if file.startswith("appmanifest_") and file.endswith(".acf"):
                    manifest_path = os.path.join(steamapps, file)
                    try:
                        with open(manifest_path, 'r', encoding='utf-8', errors='ignore') as f:
                            content = f.read()
                            # Parse simple key-value format
                            app_id = None
                            name = None
                            for line in content.split('\n'):
                                line = line.strip()
                                if line.startswith('"appid"'):
                                    app_id = line.split('"')[3]
                                elif line.startswith('"name"'):
                                    name = line.split('"')[3]
                            
                            if app_id and name:
                                games[name] = f"steam://rungameid/{app_id}"
                    except Exception as e:
                        print(f"[SCAN] Warning reading Steam manifest {file}: {e}")
        except Exception as e:
            print(f"[SCAN] Warning scanning Steam manifests: {e}")
    
    return games


def scan_epic_manifests():
    """
    Scan Epic Games Launcher manifest files to discover installed games.
    Returns a dict mapping game names to epic://launch/{appname} launch URLs.
    """
    games = {}
    
    epic_manifests_path = r"C:\ProgramData\Epic\EpicGamesLauncher\Data\Manifests"
    if not os.path.exists(epic_manifests_path):
        return games
    
    try:
        for file in os.listdir(epic_manifests_path):
            if file.endswith(".item"):
                manifest_path = os.path.join(epic_manifests_path, file)
                try:
                    with open(manifest_path, 'r', encoding='utf-8', errors='ignore') as f:
                        content = f.read()
                        # Parse JSON format
                        import json
                        data = json.loads(content)
                        
                        # Extract app name and display name
                        app_name = data.get("AppName")
                        display_name = data.get("DisplayName") or app_name
                        
                        if app_name and display_name:
                            games[display_name] = f"com.epicgames.launcher://apps/{app_name}?action=launch"
                except json.JSONDecodeError:
                    pass
                except Exception as e:
                    print(f"[SCAN] Warning reading Epic manifest {file}: {e}")
    except Exception as e:
        print(f"[SCAN] Warning scanning Epic manifests: {e}")
    
    return games


def refresh_app_cache():
    """
    Refresh the cached list of discovered applications and games.
    """
    global DISCOVERED_APPS, DISCOVERED_GAMES
    
    print("[SCAN] Refreshing application cache...")
    DISCOVERED_APPS = scan_start_menu()
    
    # Scan games from multiple sources
    steam_games = scan_steam_manifests()
    epic_games = scan_epic_manifests()
    
    # Merge all games (Start Menu Steam shortcuts + Steam manifests + Epic manifests)
    DISCOVERED_GAMES = {**steam_games, **epic_games}
    
    total_apps = len(DISCOVERED_APPS) + len(DISCOVERED_GAMES)
    print(f"[SCAN] Discovered {len(DISCOVERED_APPS)} apps and {len(DISCOVERED_GAMES)} games")
    print(f"[SCAN] Games breakdown: {len(steam_games)} from Steam, {len(epic_games)} from Epic")
    
    return f"✓ Refreshed app cache: {len(DISCOVERED_APPS)} apps, {len(DISCOVERED_GAMES)} games"


def find_best_match(query: str, search_dict: dict) -> tuple:
    """
    Find the best matching app/game name using fuzzy matching.
    
    Args:
        query: User's search query
        search_dict: Dict of name -> path to search in
        
    Returns:
        Tuple of (matched_name, path) or (None, None) if no match
    """
    query_lower = query.lower().strip()
    
    # First try exact match (case-insensitive)
    for name, path in search_dict.items():
        if name.lower() == query_lower:
            return name, path
    
    # Then try partial match (query is contained in name or vice versa)
    for name, path in search_dict.items():
        if query_lower in name.lower() or name.lower() in query_lower:
            return name, path
    
    # Finally try fuzzy matching
    names = list(search_dict.keys())
    matches = get_close_matches(query, names, n=1, cutoff=0.6)
    if matches:
        return matches[0], search_dict[matches[0]]
    
    return None, None


# Whitelist of allowed applications (fallback if dynamic discovery fails)
ALLOWED_APPLICATIONS = {
    "chrome": r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "chrome-beta": r"C:\Program Files\Google\Chrome Beta\Application\chrome.exe",
    "firefox": r"C:\Program Files\Mozilla Firefox\firefox.exe",
    "edge": r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    "notepad": "notepad.exe",
    "notepad++": r"C:\Program Files\Notepad++\notepad++.exe",
    "calculator": "calc.exe",
    "calculator+": r"C:\Program Files\Calculator+\Calculator+.exe",
    "vscode": r"C:\Users\huseyn1211\AppData\Local\Programs\Microsoft VS Code\Code.exe",
    "code": r"C:\Users\huseyn1211\AppData\Local\Programs\Microsoft VS Code\Code.exe",
    "explorer": "explorer.exe",
    "cmd": "cmd.exe",
    "powershell": "powershell.exe",
    "terminal": "wt.exe",  # Windows Terminal
    "discord": r"C:\Users\huseyn1211\AppData\Local\Discord\Update.exe",
    "spotify": r"C:\Users\huseyn1211\AppData\Roaming\Spotify\Spotify.exe",
    "vlc": r"C:\Program Files\VideoLAN\VLC\vlc.exe",
}

# Whitelist of allowed folder paths (name -> path)
ALLOWED_FOLDERS = {
    "downloads": str(Path.home() / "Downloads"),
    "documents": str(Path.home() / "Documents"),
    "desktop": str(Path.home() / "Desktop"),
    "pictures": str(Path.home() / "Pictures"),
    "music": str(Path.home() / "Music"),
    "videos": str(Path.home() / "Videos"),
    "home": str(Path.home()),
    "jarvis": r"c:\huseyn\Jarvis",
}


def open_application(name: str) -> str:
    """
    Open an application using dynamic discovery or fallback whitelist.
    Handles both .exe/.lnk files and URL protocol launches (steam://, epic://).
    
    Args:
        name: Name of the application (e.g., "chrome", "notepad", "fall guys")
        
    Returns:
        Success/failure message
    """
    name_lower = name.lower().strip()
    
    # First try dynamic discovery (apps + games)
    combined_apps = {**DISCOVERED_APPS, **DISCOVERED_GAMES}
    matched_name, path = find_best_match(name, combined_apps)
    
    if matched_name and path:
        try:
            # Check if it's a URL protocol (steam://, epic://, etc.)
            if path.startswith(("steam://", "com.epicgames.launcher://", "epic://")):
                os.startfile(path)
                return f"✓ Opened {matched_name}"
            elif path.endswith(".lnk"):
                # It's a shortcut, use os.startfile
                os.startfile(path)
            else:
                # It's an executable
                os.startfile(path)
            return f"✓ Opened {matched_name}"
        except Exception as e:
            return f"⚠ Failed to open {matched_name}: {e}"
    
    # Fallback to hardcoded whitelist
    if name_lower in ALLOWED_APPLICATIONS:
        app_path = ALLOWED_APPLICATIONS[name_lower]
        try:
            if app_path.endswith(".exe") and "\\" in app_path:
                os.startfile(app_path)
            else:
                subprocess.Popen([app_path], shell=True)
            return f"✓ Opened {name}"
        except Exception as e:
            return f"⚠ Failed to open {name}: {e}"
    
    # Not found anywhere
    return f"⚠ I don't see '{name}' installed on this system, sir. Try 'refresh my apps list' if you recently installed something new."


def list_apps() -> str:
    """
    List discovered applications and games.
    Returns a formatted string showing what's available.
    """
    if not DISCOVERED_APPS and not DISCOVERED_GAMES:
        return "No apps discovered yet. Say 'refresh my apps list' to scan your system."
    
    result = []
    
    if DISCOVERED_APPS:
        result.append(f"**Applications ({len(DISCOVERED_APPS)}):**")
        # Show first 20 apps alphabetically
        sorted_apps = sorted(DISCOVERED_APPS.keys())[:20]
        for app in sorted_apps:
            result.append(f"  - {app}")
        if len(DISCOVERED_APPS) > 20:
            result.append(f"  ... and {len(DISCOVERED_APPS) - 20} more")
    
    if DISCOVERED_GAMES:
        result.append(f"\n**Games ({len(DISCOVERED_GAMES)}):**")
        # Show first 20 games alphabetically
        sorted_games = sorted(DISCOVERED_GAMES.keys())[:20]
        for game in sorted_games:
            result.append(f"  - {game}")
        if len(DISCOVERED_GAMES) > 20:
            result.append(f"  ... and {len(DISCOVERED_GAMES) - 20} more")
    
    return "\n".join(result)


def switch_interaction_mode(mode: str) -> str:
    """
    Switch between text and voice interaction modes.
    
    Args:
        mode: "text" or "voice"
        
    Returns:
        Success message
    """
    mode = mode.lower().strip()
    
    if mode not in ["text", "voice"]:
        return f"⚠ Invalid mode: {mode}. Use 'text' or 'voice'."
    
    state.interaction_mode = mode
    mode_name = "TEXT mode (keyboard input, silent output)" if mode == "text" else "VOICE mode (voice input + audio output)"
    return f"✓ Switched to {mode_name}"


def switch_language(language: str) -> str:
    """
    Switch between English and Turkish language.
    
    Args:
        language: "english" or "turkish"
        
    Returns:
        Success message
    """
    lang = language.lower().strip()
    
    if lang in ["english", "en"]:
        state.language = "en"
        return "✓ Switched to ENGLISH mode"
    elif lang in ["turkish", "tr", "türkçe"]:
        state.language = "tr"
        return "✓ Switched to TURKISH mode"
    else:
        return f"⚠ Invalid language: {language}. Use 'english' or 'turkish'."


def get_ai_consensus(question: str) -> str:
    """
    Query multiple AI APIs to get consensus on complex/important questions.
    This is an opt-in feature for when accuracy matters more than speed.
    Currently supports Gemini (primary) and Groq (if API key configured).
    
    Args:
        question: The question to get consensus on
        
    Returns:
        Combined responses from multiple AIs for synthesis
    """
    import os
    from dotenv import load_dotenv
    
    load_dotenv()
    
    responses = []
    
    # Response 1: Already have Gemini's response (this function is called by Gemini)
    # So we'll query a second AI for comparison
    
    # Try Groq if API key is configured
    groq_api_key = os.getenv("GROQ_API_KEY")
    if groq_api_key:
        try:
            groq_response = query_groq(question, groq_api_key)
            if groq_response:
                responses.append(f"Groq AI: {groq_response}")
        except Exception as e:
            responses.append(f"Groq AI: Error - {e}")
    else:
        responses.append("Groq AI: Not configured (add GROQ_API_KEY to .env for consensus)")
    
    # Format for Gemini to synthesize
    if responses:
        return f"Multi-AI consensus responses:\n" + "\n".join(responses) + "\n\nPlease synthesize these into a single best answer, noting any significant disagreements."
    else:
        return "No additional AI responses available for consensus."


def query_groq(question: str, api_key: str) -> str:
    """
    Query Groq API for a response.
    
    Args:
        question: The question to ask
        api_key: Groq API key
        
    Returns:
        Groq's response text
    """
    try:
        url = "https://api.groq.com/openai/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        data = {
            "model": "llama3-70b-8192",  # Fast, capable model
            "messages": [
                {"role": "system", "content": "You are a helpful AI assistant. Provide concise, accurate answers."},
                {"role": "user", "content": question}
            ],
            "temperature": 0.7,
            "max_tokens": 1000
        }
        
        response = requests.post(url, headers=headers, json=data, timeout=10)
        response.raise_for_status()
        
        result = response.json()
        return result["choices"][0]["message"]["content"]
    except Exception as e:
        raise Exception(f"Groq API error: {e}")


def open_website(url: str) -> str:
    """
    Open a URL in the default browser.
    
    Args:
        url: URL to open (can be with or without https://)
        
    Returns:
        Success/failure message
    """
    url = url.strip()
    
    # Add https:// if missing
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    
    try:
        os.startfile(url)
        return f"✓ Opened {url}"
    except Exception as e:
        return f"⚠ Failed to open {url}: {e}"


def open_folder(name: str) -> str:
    """
    Open a whitelisted folder in File Explorer.
    
    Args:
        name: Name of the folder (e.g., "downloads", "documents")
        
    Returns:
        Success/failure message
    """
    name_lower = name.lower().strip()
    
    if name_lower not in ALLOWED_FOLDERS:
        available = ", ".join(sorted(ALLOWED_FOLDERS.keys()))
        return f"⚠ Folder '{name}' not in whitelist. Available folders: {available}"
    
    folder_path = ALLOWED_FOLDERS[name_lower]
    
    try:
        os.startfile(folder_path)
        return f"✓ Opened {name} folder"
    except Exception as e:
        return f"⚠ Failed to open {name} folder: {e}"


def list_allowed_actions() -> str:
    """
    Return a formatted list of all available actions for display.
    """
    apps = ", ".join(sorted(ALLOWED_APPLICATIONS.keys()))
    folders = ", ".join(sorted(ALLOWED_FOLDERS.keys()))
    
    return f"""
Available Actions:
- Applications: {apps}
- Folders: {folders}
- Websites: Any URL (e.g., "open youtube.com")
"""


# For testing
if __name__ == "__main__":
    print(list_allowed_actions())
