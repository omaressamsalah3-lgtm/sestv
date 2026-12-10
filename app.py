#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
تشغيل NOVA CINEMA محلياً:  python app.py
ثم افتح:                http://127.0.0.1:8080

المطور: Nova AI
"""

import os
from api.index import app  # WSGI app (also used by Vercel)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    print("=" * 58)
    print("  NOVA CINEMA — أساطير الشاشة، بين يديك")
    print(f"  http://127.0.0.1:{port}")
    print("=" * 58)
    app.run(host="0.0.0.0", port=port, debug=os.environ.get("NOVA_DEBUG") == "1")
