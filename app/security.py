import base64
import hashlib
import hmac
import os
import secrets
import threading
import time
from collections import OrderedDict, deque
from fastapi import HTTPException

buckets = OrderedDict()
lock = threading.Lock()


def limit(key, cap, seconds=60):
    now = time.monotonic()
    with lock:
        entries = buckets.setdefault(key, deque())
        buckets.move_to_end(key)
        while entries and entries[0] <= now - seconds:
            entries.popleft()
        if len(entries) >= cap:
            raise HTTPException(
                429, "Rate limit reached", headers={"Retry-After": str(seconds)}
            )
        entries.append(now)
        if len(buckets) > 10000:
            buckets.popitem(last=False)


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def password_hash(password, salt=None):
    salt = salt or secrets.token_bytes(16)
    derived = hashlib.scrypt(
        password.encode(), salt=salt, n=2**15, r=8, p=1, maxmem=64 * 1024 * 1024
    )
    return base64.b64encode(salt + derived).decode()


def matches(password, stored):
    raw = base64.b64decode(stored)
    return hmac.compare_digest(password_hash(password, raw[:16]), stored)


def session(c, owner, response):
    token = secrets.token_urlsafe(32)
    c.execute(
        "INSERT INTO sessions VALUES(%s,%s,now()+interval '2 hours')",
        (digest(token), owner),
    )
    response.set_cookie(
        "flowguard_session",
        token,
        httponly=True,
        secure=os.getenv("SECURE_COOKIES", "false").lower() == "true",
        samesite="lax",
        max_age=7200,
        path="/",
    )


def user(c, request, required=True):
    token = request.cookies.get("flowguard_session", "")
    found = (
        c.execute(
            """SELECT u.id,u.email,u.guest FROM sessions s JOIN users u ON u.id=s.owner
                      WHERE s.digest=%s AND s.expires>now()""",
            (digest(token),),
        ).fetchone()
        if token
        else None
    )
    if required and not found:
        raise HTTPException(401, "Sign in or start a demo session")
    return found


def access(c, request, aid, write=False):
    owner = user(c, request, False)
    row = c.execute(
        "SELECT * FROM applications WHERE id=%s AND (owner=%s OR mode='replay')",
        (aid, owner["id"] if owner else None),
    ).fetchone()
    if row is None or (write and row["mode"] == "replay"):
        raise HTTPException(404, "Application unavailable")
    return row
