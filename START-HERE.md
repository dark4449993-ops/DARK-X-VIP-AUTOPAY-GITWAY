# FamPay Auto Payment Gateway

    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt
    cp .env.example .env
    python3 run.py

Open http://localhost:8000. Set FAMGATE_ADMIN_EMAILS in .env and sign up with that email first.
Live use: put the app behind an HTTPS reverse proxy; set TRUSTED_PROXY_IPS to the proxy IP,
COOKIE_SECURE=1, APP_ENV=production, and PUBLIC_BASE_URL to the public HTTPS origin.
QR uses the exact amount. If two orders share an amount, the payer confirms with the UTR.

Run the local regression suite with `python3 -m unittest discover -s tests -v`.

## Railway deployment

Push the project files to the repository root of a GitHub repo, then connect that repo as a Railway service. Set the Start Command to `python run.py`. Add a Railway Volume mounted at `/app/data`, then set `FAMGATE_DATA_DIR=/app/data`; without the volume, SQLite records and the generated vault key can be lost on redeploy.

Set these service variables in Railway: `HOST=0.0.0.0`, `FAMGATE_ADMIN_EMAILS=your-email@example.com`, `APP_ENV=production`, and `COOKIE_SECURE=1`. Generate the Railway public domain, then set `PUBLIC_BASE_URL` to that exact `https://` URL. Railway supplies `PORT` automatically. Check Railway's current plan, credits, and volume usage before deploying; hosting and storage are not guaranteed to remain free.

Never commit `.env` or paste payment credentials into GitHub. Add provider secrets only in Railway's Variables tab. Sign up using the admin email configured above.
