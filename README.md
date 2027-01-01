# Formula 1 V2 — Online Edition

The original Racing Garage interface is kept in `templates/index.html`. The new Flask API stores accounts and account state in a shared SQLite database, so registrations made on different phones are visible to the administrator through the server.

## Run locally in Termux

```sh
cd Formula1_V2_Online
python -m pip install -r requirements.txt
ADMIN_PASSWORD='Set-A-Strong-Admin-Password' python app.py
```

Open `http://127.0.0.1:5000` on the same phone. For another phone on the same Wi-Fi, open `http://YOUR-TERMUX-LAN-IP:5000`.

## Admin account

- Phone: `0758878297`
- Password: set `ADMIN_PASSWORD` in the hosting environment before first startup.
- Never use the sample/default password in production. The administrator is seeded on first database initialization.

## Deploy online

Deploy this folder to Render using `render.yaml`. Add a persistent disk mounted at `/var/data` (already described in the blueprint), and set a strong `ADMIN_PASSWORD` environment variable. Set `ADMIN_PHONE` if you want a different admin phone. Once deployed, the platform URL is the shared address all users should open.

## Important

- Internet is required for account registration, login and syncing.
- User accounts and passwords are stored on the server; passwords are PBKDF2-hashed.
- Admin user list is loaded from the shared server database, not the phone's local storage.
- This package adds shared account storage and an admin user directory. Payment transfers are not automatically verified by this code; deposit and withdrawal actions remain requests for administrator review.
- Back up the persistent database regularly. Configure HTTPS on the public host.
