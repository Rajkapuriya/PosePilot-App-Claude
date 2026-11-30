# Testing on a physical device (no Docker)

You run one command on the PC, install the app once on the phone, and then JavaScript changes reload instantly. Expo Go is **not** supported because the app uses native camera and pose-estimation modules.

## 1. Start the backend

```powershell
cd backend
uv sync
uv run python -m app.devserver
```

The first start takes about a minute. It prints the address the phone must use, for example `http://192.168.1.89:8000`. Everything runs in that one process on that one port:

| Normally | In the dev server |
|---|---|
| PostgreSQL | Real PostgreSQL from embedded binaries, loopback only |
| Redis + Celery | In-process |
| S3 | Files in `backend/.devdata/objects`, with signed, expiring URLs |
| Email | A page: `<address>/dev-mailbox` (open it **on the phone** to tap verification links) |

- Allow Python through Windows Firewall on **Private** networks if Windows asks. Metro also needs port 8081.
- The server listens on your network. Use it only on a Wi-Fi you trust: anyone on it can open the mailbox page.
- Data is kept in `backend/.devdata` (git-ignored). Delete that folder to start fresh.
- If the address is wrong (several network adapters), pass `--host-ip 192.168.x.x`.
- To check the whole flow without a phone: `uv run python scripts/dev_smoke.py http://127.0.0.1:8000`.

## 2. Optional: turn on Gemini (free tier)

1. Create a key at <https://aistudio.google.com/apikey>. Never paste it into chat, code or the mobile app.
2. Copy `backend/.env.example` to `backend/.env` and set:
   ```
   PP_AI_PROVIDER=gemini
   PP_GEMINI_API_KEY=<your key>
   ```
3. Check it (sends one generated picture, no photos): `uv run python -m app.cli check-gemini`

What the free tier does and does not do here:

| | |
|---|---|
| Pose instructions | Rewritten in the app language (English, Hindi, Gujarati) from our own text |
| Scene analysis | Only for users who turned on **research consent**. Otherwise the basic, labelled mock analysis is used |
| Photos of people (reference photos) | **Never sent** |
| Preview images | **Still mock.** Google lists every image model as not available on the free tier |

Google's terms for unpaid use say it may use what you send to improve its products, that human reviewers may read it, and not to submit personal information. So **test with photos of places without people**. The backend refuses to start in staging or production with the free tier.

## 3. Install the app on an Android phone (Android 8.0 or newer)

1. `copy apps\mobile\.env.example apps\mobile\.env` and set `EXPO_PUBLIC_API_URL` to the printed address.
2. Build in Expo's cloud (no Android Studio needed; free account, free-tier queue limits apply):
   ```powershell
   cd apps/mobile
   npx eas-cli@latest login
   npx eas-cli@latest init
   npx eas-cli@latest build --profile development --platform android
   ```
   Open the build link on the phone and install the APK.
3. Every day: `npx expo start --dev-client`, then scan the QR code (same Wi-Fi).

Rebuild only when native packages change. **Phase 3 adds native packages, so a build made before it will not work.** iPhone builds need a paid Apple Developer account (US$99/year), which needs approval first.

## 4. Test script

**Guided camera (Phase 3): the important part, because none of it can be tested without a device**

| # | Do | Expect |
|---|---|---|
| 1 | Camera tab → *Hands on hips* → Allow camera | Permission is asked only after tapping *Allow camera*; preview appears with a purple outline |
| 2 | Deny the permission instead | Explanation and *Open Settings*, no dead button |
| 3 | Someone stands in front, whole body visible | White skeleton follows **their actual body**. If it is shifted, rotated, mirrored or delayed, note which |
| 4 | They raise the **left** arm too high | Voice says *lower your left arm*. **Check left/right is correct, on both the back and the front camera** |
| 5 | They match the outline | *Almost there* → *Great, hold it!* after about a second; vibration; skeleton turns green |
| 6 | Step too close, too far, to one side | *Step back* / *come closer* / *move to your left or right*, correct from their side |
| 7 | Turn on *Auto*, hold the pose | Photo is taken after about 2 seconds, once. With *Auto* off it never happens |
| 8 | Timer 3 s, 10 s; tap the shutter again | Countdown shown and spoken; second tap cancels |
| 9 | *Tripod* mode | Voice turns on, 10 s timer, audible from a few metres |
| 10 | Review → *Retake*, *Save to phone*, *Keep and compare* | Retake returns; phone asks only for permission to save; keep uploads and shows side by side |
| 11 | Seated pose (e.g. *Seated portrait, hands in lap*), also from a wheelchair if possible | Judged on the upper body only |
| 12 | Two-person pose | Says live matching works for one person and shows the steps |
| 13 | Airplane mode → Camera tab → guided camera | Works. Only *Keep and compare* needs a connection |
| 14 | Use it for 5 minutes | Note phone model, heat, battery drop, and whether guidance feels smooth |
| 15 | Backlight, dim room | Light tips appear and make sense |
| 16 | Language Hindi / Gujarati | Spoken guidance uses that language (needs the phone's voice for it) |
| 17 | TalkBack on, *Voice* off | Guidance is announced; every control has a name and state |

**Phase 2 flows**

| # | Do | Expect |
|---|---|---|
| 18 | Register → consents → verify the email from `/dev-mailbox` | Credit pill shows 4 |
| 19 | Reference photos → add by gallery and by camera | Quality hints; portrait photos are not stretched |
| 20 | New photoshoot → place photo → analysis → create 4 previews | Real stages; **MOCK** badge on every preview |
| 21 | Force a failure (airplane mode while tapping *Create*), change options, retry | New options are used; credits taken once |
| 22 | Cancel a running photoshoot | Refund shown |

Please report: phone model, Android version, step number, what happened. Screenshots of the skeleton help most.
