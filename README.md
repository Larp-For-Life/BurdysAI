# BURDYS

The LFL (LarpForLife) assistant for Windows 10 and 11. It speaks English and Czech, controls the PC, and is free:
the AI, the speech recognition and the voices all run on your own PC. No account, no key, and nothing is sent to an AI company.

## Install
1. Install [Python 3.11](https://www.python.org/downloads/) and [Ollama](https://ollama.com).
2. Right-click `setup.ps1` and choose **Run with PowerShell**. It downloads about 8 GB.
3. Double-click `start.bat`. Loading the AI takes about 20 seconds from an SSD, and longer from an older hard disk.

Run `setup.ps1` again after moving the folder. Ollama must be running (it normally starts with Windows).

## Use
- Hold **F9** in any program and speak after the beep. Let go when you are done. **F10** stops everything.
- Or type, or hold **Hold to talk** in the window.
- **Wake word** (off until you turn it on): say "Hej Burdysi" and then what you want. It pauses while a listed game runs.
- Control the PC: "odpoj mě z Discordu", "ztlum mě", "přeskoč písničku", "open Notepad and write hello".
- Discord messages: "napiš Petrovi, že dorazím v osm", "zeptej se Petra, jestli dneska přijde" (it sends "Přijdeš dneska?"),
  "write Petr something nice for Christmas".
- Drawings in Paint. Ready-made, also in your colours: house, castle, dragon, knight, sword, shield (LFL logo), crown,
  tent, pirate ship, tree, Christmas tree, snowman, flower, mountains, heart, cat, dog, car, rocket, robot and person.
  Anything else is improvised by the AI and looks much simpler.
- Work in programs: "zapni mřížku v Malování", "co je napsáno v okně Brave?". It reads the names of the buttons and the text
  in the window, about 5 seconds per step. Photos and games need a real picture, which takes 40 seconds or more.
  If you only ask a question, it changes nothing.
- Files: "napiš do poznámkového bloku nákupní seznam a ulož ho na plochu jako nákup", "save it in my documents as rules".
- Company questions: put `.txt`, `.md`, `.pdf` or `.docx` files in `knowledge`. Scanned PDFs without text won't work.
  Delete `SAMPLE-lfl-info.md`, which is made up.
- If it answers in the wrong language, pick Čeština or English at the top.
- **Sleep** frees the graphics card. Use it before playing a game.
- Reminders only appear while BURDYS is open. Missed ones appear the next time it starts.

BURDYS uses your real mouse and keyboard, so let it finish. Moving the mouse firmly, Esc or F10 stops it.

## Settings
`config.json` holds the general settings. Put your private ones, such as friends' names, in `config.local.json`
(see `config.local.example.json`); that file stays on your PC. Restart BURDYS afterwards.
- `model`: any Ollama model with tools and vision. Bigger is smarter, but it has to fit: the 9B model needs about 6 GB of
  free memory (graphics card and normal memory together), a 27B about 18 GB and a 35B about 25 GB.
- `gpu_layers`: only needed when everything on the PC gets very slow while BURDYS thinks, because the graphics card is full.
  It limits how much of the AI goes on the card. For the 9B model on a 6 GB card, 16 works well.
- `names`: people and apps it should know, with ways they get misheard in the brackets.
- `microphone`: part of your microphone's name. Leave it empty to use the Windows default.
- `approved_apps`: apps that open without asking, with other names for them.
- `file_folders`: where it may look for your files. "Desktop", "Documents" and "Downloads" are found even if OneDrive moved
  them; other folders need their whole path.
- `talk_key`, `stop_key`: other keys instead of F9 and F10.
- `wake_names`: the first two are the wake word; the rest are ways it is misheard.
- `phrases`: words that are often misheard, in the brackets, and what they should be.
- `no_control_while_running`: games that block mouse and keyboard control while they run.

## Safety
The AI model is an "unrestricted" version, so it may say things other assistants refuse to say. What it may *do* is
decided by the program, not by the AI:
- It asks once per task, then does all the steps.
- It asks again before steps that can't be undone (send, delete, buy, overwrite, install), before using another program
  after looking at the screen, and for every step after reading a company document, so hidden text can't give it orders.
- A Discord message always shows the person and the exact text first.
- It sees only the program it is working in, and clicks outside it are refused.
- It saves only documents and pictures, never programs or scripts, and asks before replacing a file.
- It can't type into password fields, or control terminals, code editors, password managers or itself.
- It stops while a listed game runs, because anti-cheat may object.
- Sound for the wake word is never saved.

Chats, tasks and a list of actions (including messages) are saved unencrypted in `data` on this PC.
If something goes wrong, `data/actions.log` shows what BURDYS really did.

## Check it
    .venv\Scripts\python.exe -m pytest
    .venv\Scripts\python.exe tests\benchmark_brain.py
    .venv\Scripts\python.exe tests\check_hearing.py

The second one gives the real AI 58 requests without touching your PC (about 8 minutes). The last one asks you to read
sentences aloud and counts the wrong words.

## Licences
Qwen 3.5 (AI) is by Alibaba, Apache 2.0; the unrestricted version is by huihui.ai. Parakeet (speech recognition) is by
NVIDIA, CC BY 4.0. Silero (voice detection) is MIT. Piper (voices) is GPL: fine for use inside LFL, but get
advice before selling or distributing BURDYS. The voice recordings are CC0 (Czech) and public domain (English).
