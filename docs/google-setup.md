# Google Drive and Sheets setup (one developer login)

Droplet signs in to Google with **one developer Google account** (decided 14 Dec).
That account's refresh token goes in `backend/.env`, like the Slack bot token.
Every Drive and Sheets step runs as that account, so the sheets and folders you
use in a demo must belong to it, or be shared with it.

This takes about 10 minutes and is done once.

## 1. Create the Google Cloud project

1. Open <https://console.cloud.google.com/> and sign in with the Google account Droplet should use.
2. Create a project named **Droplet**, and select it.
3. Go to **APIs & Services > Library**. Search for and **Enable** both of these:
   - **Google Sheets API**
   - **Google Drive API**

## 2. Set up sign-in (Google Auth Platform)

1. Go to **Google Auth Platform** (APIs & Services > OAuth consent screen opens it). Press **Get started**.
2. **App information:** app name `Droplet`, and your email as the support email.
3. **Audience:** choose **External**.
4. **Contact information:** your email. Agree to the policy and press **Create**.
5. Open **Audience**. Under **Test users**, press **Add users** and add the same Google account.
   Leave the app in **Testing**.

## 3. Create the client

1. Open **Clients** and press **Create client**.
2. **Application type:** **Desktop app**. Name: `Droplet backend`. Press **Create**.
3. Copy the **Client ID** and **Client secret** into `backend/.env`:

```
GOOGLE_CLIENT_ID=paste-the-client-id
GOOGLE_CLIENT_SECRET=paste-the-client-secret
```

## 4. Get the refresh token

From the `backend` folder, with the virtual environment active:

```
python scripts/google_refresh_token.py
```

A browser tab opens. Sign in with the same account. Google shows "Google hasn't
verified this app": press **Continue** (it's your own app in Testing). Tick both
permissions and press **Continue**. The terminal prints a line like:

```
GOOGLE_REFRESH_TOKEN=1//0g...
```

Paste that line into `backend/.env` and restart the backend.

## 5. Check it

- `GET /api/apps` (or the step form) shows Google Sheets and Google Drive as ready.
- In a Sheets step, the spreadsheet list shows your sheets.

## Before the review

While the app is in **Testing**, Google stops the refresh token after **7 days**.
Run step 4 again the day before the review (or any time a Google step says
"Droplet's Google sign-in has expired"), paste the new line and restart.

Never commit `backend/.env`. Only `backend/.env.example` (with empty values) goes to GitHub.