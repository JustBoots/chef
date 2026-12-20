# ChefPresence

Chef-powered Windows desktop utility for custom Discord Rich Presence.

## Capabilities
- Set custom activity details and state through Discord desktop IPC.
- Override the displayed Playing name through Discord's official Social SDK Activity::SetName API.
- Preview text, save settings, and clear the activity.
- Includes a Chef plugin and an example .chef script.
- Never uses a Discord user token, password, cookie, self-bot, or unofficial account endpoint.

## Requirements
Windows 10/11, Python 3.10+, Discord desktop, and a registered Discord application with its numeric Application ID.

## Run
Double-click launch.bat, or run py -3 app.py. Enter the Application ID from https://discord.com/developers/applications. Settings are saved in config.json.

## Custom displayed name
Discord's normal desktop RPC exposes details and state, but not a writable activity name. The name override uses the official Social SDK.

1. Create/select your app in the Discord Developer Portal.
2. Enable Discord Social SDK for that app.
3. Download the C++ SDK from the app's Downloads section.
4. Extract it so native/lib/discord_social_sdk/include/discordpp.h exists.
5. Install Visual Studio Build Tools with C++ workload and CMake.
6. In ChefPresence/native run: cmake -S . -B build
7. Then run: cmake --build build --config Release

The executable and discord_partner_sdk.dll should appear in native/build/Release. Restart ChefPresence. If the bridge is not built, details/state still work, but Discord displays the registered application name.

The native helper uses direct Rich Presence RPC: SetApplicationId and UpdateRichPresence without Client::Connect or OAuth. Discord desktop must be running.

## Use from Chef
From the Chef repository root:
python chef.py --plugins .\ChefPresence\ChefPlugins .\ChefPresence\ChefPresence.chef

Edit the placeholder ID in the Chef script first. The plugin exposes set_activity, clear_activity, disconnect, and is_connected.

## Tests
Run py -3 -m unittest discover -s tests -v from this folder.

This changes Rich Presence, not the account's custom status message. Discord controls text rendering and may truncate or filter fields.
