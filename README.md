# FutureByte: free setup (no card needed)

Two Hinglish classroom Shorts a day (one 60-second, one 2-minute), about 8 AM and 8 PM IST, plus a wide weekly video on Sunday evening once there are at least four videos that week. Use a laptop for setup.

## 1. Put the code on GitHub
1. Create a free account at github.com, then **New repository**, name it `ai-class`, choose **Public**.
2. Unzip `ai-class.zip`. On the repository page choose **uploading an existing file**, drag in everything inside the folder, and **Commit**.
3. Check that `.github/workflows/make.yml` is there. Hidden folders are often skipped. If it is missing:
   **Add file > Create new file**, type that exact path as the name, paste the contents of `make.yml`, **Commit**.

## 2. Turn on the app
**Settings > Pages > Source: GitHub Actions**.

## 3. Test without any key
**Actions > Make video > Run workflow**, tick **sample**, run. When it turns green, open
`https://YOUR-USERNAME.github.io/ai-class/`

## 4. Free AI key for real news
1. Go to aistudio.google.com, choose **Get API key**. Do not add billing.
2. In GitHub: **Settings > Secrets and variables > Actions > New repository secret**.
   Name `GEMINI_API_KEY`, value = your key.
3. Run the workflow again with **sample** unticked.

## 5. Phone and notifications
1. iPhone (iOS 16.4+): open the link in Safari, **Share > Add to Home Screen**, open the new icon.
   Android: open in Chrome, **Add to Home screen**.
2. Tap **Turn on notifications**, copy the text, save it as a secret named `PUSH_CONFIG`.
3. For a second device, put both texts in one list: `[ {first}, {second} ]`

## Every day
Open the app, watch the video, open **Script and sources**, check the facts, tick the box, download, upload to YouTube.

## Learning agent
Tap **Good style** or **Improve**, then **Submit** the GitHub page that opens. Later videos favour the
opening styles you liked. It does not read YouTube statistics yet; we add that once your channel exists.

## Your 60-second against 2-minute test
After your channel has about 10 of each, compare **average percentage viewed** in YouTube Studio.

## Pinned comment
Open **Pinned comment** in the app, add your own opinion, copy it, post it on your video and pin it.

## Emotions and voice
Teachers show a mood for each line (face, emoji and voice). To change the speaking rate, edit `TEMPO` in `app/video.py`
(1.12 now; 1.0 is slower).

## Good to know
- The repository and the app link are public. Never put a key in a file, only in Secrets.
- Free limits can change. Google may use free-tier prompts to improve its products (we send only public news).
- Scheduled runs on GitHub can start late.
- GitHub may pause schedules on a quiet repository. If it emails you, press **Enable** on the Actions page.
- AI can get facts wrong. Never skip the fact check.
- The voice is the open Kokoro model (Apache 2.0).
