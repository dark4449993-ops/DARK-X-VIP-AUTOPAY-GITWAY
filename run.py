# -*- coding: utf-8 -*-
"""FamPay Auto Payment Gateway launcher. Usage:  python3 run.py"""
import os
import sys

import uvicorn

if __name__ == "__main__":
    try:
        from dotenv import load_dotenv
        load_dotenv(os.path.join(os.path.dirname(__file__), ".env"), override=False)
    except Exception:
        pass

    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8000"))
    reload_ = os.environ.get("RELOAD", "0") == "1"
    # Bind to all interfaces so Railway/Docker ingress can reach the app.
    # Restrict forwarded headers to proxy IPs configured by the operator.
    uvicorn.run("app:app", host=host, port=port, reload=reload_, access_log=True,
                proxy_headers=True, forwarded_allow_ips=os.environ.get("TRUSTED_PROXY_IPS", "127.0.0.1"))
