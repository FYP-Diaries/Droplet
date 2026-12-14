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
