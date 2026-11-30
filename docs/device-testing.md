# Testing on a physical device

This guide gets the Phase 2 app running on a real phone against a backend on your PC. It uses the **mock AI provider**: previews are stick-figure images stamped "MOCK PREVIEW - NOT AI". They are not AI output, and no paid service is involved.

> Expo Go is **not** supported. The app needs native modules (secure storage, MMKV), so you install a **development build** once, and after that JavaScript changes reload instantly.

## 1. What you need

| Item | Android test device | iPhone test device |
|---|---|---|
| Development build | **Option A:** local build (Android Studio). **Option B:** EAS cloud build (free Expo account; free-tier build queue limits apply, check Expo pricing) | EAS cloud build. Needs an **Apple Developer Program** membership (US$99/yr, a paid service that needs your approval) so the device can be registered for internal distribution |
| Same Wi-Fi as the PC | Yes | Yes |
| Backend stack on the PC | Docker Desktop (recommended), see §2 | same |

**Disk space:** drive C: on this machine has very little free space (~1 GB at the time of writing). Docker Desktop and the Android SDK each need several GB. Put both on **E:**:
- Docker Desktop: *Settings → Resources → Advanced → Disk image location*.
- Android Studio: choose an SDK path on E: (for example `E:\Android\Sdk`) during setup.

## 2. Start the backend so the phone can reach it

1. Find your PC's LAN IP: run `ipconfig` and look for the *IPv4 Address* of your Wi-Fi adapter (for example `192.168.1.23`).
2. Allow inbound TCP **8000** (API), **9000** (MinIO object storage) and **8081** (Metro bundler) on *Private* networks in Windows Defender Firewall.
3. Start the stack. Presigned upload/download URLs must point at an address the phone can reach:

   ```powershell
   $env:PP_S3_PUBLIC_ENDPOINT_URL = "http://192.168.1.23:9000"
   # Optional, local only: grant the 4 free credits without verifying email first
   $env:PP_FREE_CREDITS_REQUIRE_VERIFIED_EMAIL = "false"
   docker compose up --build
   ```

   This runs migrations, seeds the **draft** legal documents and the 42 original pose templates, and starts the API, worker, beat scheduler, MinIO and Mailpit.
4. Check from the phone's browser: `http://192.168.1.23:8000/health/ready` should show `{"status":"ready"}`.

Emails (verification, password reset) go to **Mailpit**. Open `http://192.168.1.23:8025` **on the phone** and tap the link; the `posepilot://` link opens the app.

## 3. Install the development build

### Android, option A: local build (no Expo account)
1. Install Android Studio (SDK on E:), then enable *Developer options → USB debugging* on the phone and connect it by USB.
2. `cp apps/mobile/.env.example apps/mobile/.env`, then set `EXPO_PUBLIC_API_URL=http://192.168.1.23:8000`.
3. Run `cd apps/mobile`, then `npx expo run:android --device`.

### Android, option B: EAS cloud build (no Android Studio)
1. `cd apps/mobile`, then `npx eas-cli@latest login` (free Expo account) and `npx eas-cli@latest init`.
2. `npx eas-cli@latest build --profile development --platform android`
3. Open the build link on the phone and install the APK. You may need to allow installs from your browser.

### iPhone (EAS, paid Apple account required)
`npx eas-cli@latest device:create` (register the phone), then `npx eas-cli@latest build --profile development --platform ios`.

### Then, every day
```bash
cd apps/mobile
npx expo start --dev-client      # scan the QR code with the development build
```
The `.env` value is read by Metro on the PC, so changing the API URL only needs a Metro restart, not a rebuild.

## 4. Phase 2 test script (please note any failures)

| # | Flow | Expected |
|---|---|---|
| 1 | Register (18+ box) → consent screen: accept Terms + Privacy, and turn on *Process my photos* and *Create AI previews* | Lands on Home; credit pill shows 4 (if the free-credit email check is off, or after verifying via Mailpit) |
| 2 | Home → *My reference photos* → create profile (tick the attestation) → *Choose photo* and *Take photo* | Camera permission is asked only on *Take photo*; deny it once and check the Settings hint appears. Photos appear; quality hints show for dark or blurry photos |
| 3 | Home → *Start a photoshoot* → pick profile → add destination → wait for analysis | Mock analysis summary appears (labelled development mode) |
| 4 | Choose style and options (try *Seated* + *Wheelchair friendly*), 4 previews → *Create* | Progress screen shows real stages; tiles fill in; **MOCK** badge on each tile |
| 5 | Open a pose → *For you* / *For the photographer* tabs, safety notes, save | Instructions show; "English only" note appears if the app language is Hindi or Gujarati |
| 6 | Pose → *Took the photo?* → upload a photo | Side-by-side "AI preview" vs "Your photo", with rating |
| 7 | Start another photoshoot and cancel it straight away | Status *Cancelled*, credits refunded (pill goes back up) |
| 8 | Explore → filters (Seated, Couples, Saved), search "bench", open a pose, save it | Saved pose appears under Collections → Saved |
| 9 | Airplane mode on any screen | Offline banner; no crash; retry works after reconnecting |
| 10 | Profile → language Hindi / Gujarati; system font size at maximum | Text wraps, no truncated buttons (translations are drafts) |
| 11 | TalkBack / VoiceOver on Home, Studio and Progress | Every control is announced with a label; selected chips are announced as checked |

Report issues with the device model, OS version and steps. Logs: `docker compose logs api worker`.

## 5. What is *not* testable yet
- Live camera guidance (VisionCamera + on-device pose estimation): Phase 3.
- Real AI previews: these need approved provider API keys with spend caps.
- Purchases: Phase 4 (RevenueCat sandbox).
