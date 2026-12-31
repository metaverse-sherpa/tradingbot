import os
import hashlib
import hmac
import secrets
import threading
from functools import wraps
import time
import database
from flask import request, jsonify, g
from web_api.db_web import get_web_user_by_email, get_web_user_by_id
import utils_gcp
import logging

logger = logging.getLogger(__name__)


def hash_developer_api_key(raw_key: str) -> str:
    """Return a SHA-256 hex digest for a developer API key."""
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


def _get_signing_secret() -> bytes:
    secret = utils_gcp.get_secret("FLASK_SECRET_KEY") or os.getenv("FLASK_SECRET_KEY")
    if not secret:
        raise RuntimeError("FLASK_SECRET_KEY is required for cryptographic signing")
    return secret.encode("utf-8")


def generate_unsubscribe_token(email: str) -> str:
    """Generate an HMAC-SHA256 token for email unsubscribe links."""
    normalized = (email or "").strip().lower().encode("utf-8")
    return hmac.new(_get_signing_secret(), b"unsubscribe:" + normalized, hashlib.sha256).hexdigest()


def verify_unsubscribe_token(email: str, token: str) -> bool:
    """Verify an HMAC-SHA256 unsubscribe token in constant time."""
    if not email or not token:
        return False
    expected = generate_unsubscribe_token(email)
    return hmac.compare_digest(expected, str(token).strip())


def is_user_admin(user) -> bool:
    """Centralized admin check backed by DB role and environment-configured super admin."""
    if not user:
        return False
    if user.get("is_admin"):
        return True

    super_admin_id_env = os.getenv("SUPER_ADMIN_ID", "").strip()
    super_admin_email_env = os.getenv("SUPER_ADMIN_EMAIL", "").strip().lower()

    tg_id = user.get("telegram_chat_id")
    if tg_id is not None and super_admin_id_env:
        try:
            if int(tg_id) == int(super_admin_id_env):
                return True
        except (TypeError, ValueError):
            pass

    if super_admin_email_env and (user.get("email") or "").strip().lower() == super_admin_email_env:
        return True

    if tg_id is not None:
        try:
            tg_user = database.get_user(int(tg_id))
            if tg_user and tg_user.get("is_admin"):
                return True
        except Exception:
            pass
    return False


def require_admin(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        user = getattr(g, 'user', None)
        if not user or not is_user_admin(user):
            return jsonify({"error": "Unauthorized"}), 403
        return f(*args, **kwargs)
    return decorated

# Bounded in-memory cache for verified Firebase JWTs to avoid redundant RS256 verification on burst requests
_VERIFIED_TOKEN_CACHE = {}  # {sha256_hex: (expiry_ts, decoded_token)}
_VERIFIED_TOKEN_LOCK = threading.Lock()
_VERIFIED_TOKEN_TTL = 60.0
_VERIFIED_TOKEN_MAX = 1000

def _verify_firebase_token_cached(token):
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    now = time.time()
    with _VERIFIED_TOKEN_LOCK:
        cached = _VERIFIED_TOKEN_CACHE.get(token_hash)
        if cached is not None:
            exp_ts, decoded = cached
            if now < exp_ts:
                return decoded
            _VERIFIED_TOKEN_CACHE.pop(token_hash, None)

    decoded = firebase_auth.verify_id_token(token)
    token_exp = float(decoded.get("exp") or (now + _VERIFIED_TOKEN_TTL))
    cache_exp = min(now + _VERIFIED_TOKEN_TTL, token_exp)
    if cache_exp > now:
        with _VERIFIED_TOKEN_LOCK:
            if len(_VERIFIED_TOKEN_CACHE) >= _VERIFIED_TOKEN_MAX:
                _VERIFIED_TOKEN_CACHE.clear()
            _VERIFIED_TOKEN_CACHE[token_hash] = (cache_exp, decoded)
    return decoded

# Initialize Firebase Admin SDK
import firebase_admin
from firebase_admin import credentials, auth as firebase_auth

cred_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "firebase-adminsdk.json")
if not firebase_admin._apps:
    if os.path.exists(cred_path):
        cred = credentials.Certificate(cred_path)
        firebase_admin.initialize_app(cred)
    else:
        # Fallback to default credentials inside GCP environment
        firebase_admin.initialize_app()

def require_auth(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        # 1. Developer API Key check
        developer_api_key = request.headers.get('X-API-Key')
        if not developer_api_key:
            auth_header = request.headers.get('Authorization')
            if auth_header and auth_header.startswith('Bearer sk_'):
                developer_api_key = auth_header.split(' ')[1]
                
        if developer_api_key:
            from web_api.db_web import get_web_user_by_developer_api_key
            user = get_web_user_by_developer_api_key(developer_api_key)
            if user:
                now = int(time.time())
                expiry = user.get('premium_expiry') or 0
                if expiry > now:
                    g.user = user
                    return f(*args, **kwargs)
                else:
                    return jsonify({"error": "API Key is valid but your premium membership has expired."}), 403
            else:
                return jsonify({"error": "Invalid API Key."}), 401
                
        # 2. Firebase Session Token check
        token = None
        auth_header = request.headers.get('Authorization')
        if auth_header and auth_header.startswith('Bearer '):
            token = auth_header.split(' ')[1]
            
        if not token:
            token = request.cookies.get('session_token')
        
        if not token:
            return jsonify({"error": "Authentication required"}), 401
            
        try:
            # Verify the Firebase ID Token
            decoded_token = _verify_firebase_token_cached(token)
            email = decoded_token.get("email")
            uid = decoded_token.get("uid")
            email_verified = bool(decoded_token.get("email_verified", False))
            
            if not email:
                return jsonify({"error": "Invalid token: Email missing"}), 401
        except Exception as e:
            err_msg = str(e)
            if "expired" in err_msg.lower():
                logger.debug("Firebase token expired")
            else:
                logger.error(f"Firebase verify_id_token failed: {e}")
            return jsonify({"error": "Invalid or expired session"}), 401
            
        # Fetch user from PostgreSQL
        try:
            user = get_web_user_by_email(email)
            if user:
                existing_uid = user.get("google_id")
                # Block unverified accounts from claiming an existing account bound to a different Firebase UID
                if existing_uid and existing_uid != uid and not email_verified:
                    return jsonify({"error": "Email verification required"}), 403
                database.record_web_last_login(user["id"])
            else:
                # Dynamically provision user record locally in PostgreSQL if they exist in Firebase but not in DB
                with database.db_session() as conn:
                    c = conn.cursor()
                    created_at = int(time.time())
                    full_name = decoded_token.get("name") or email.split("@")[0]
                    c.execute('''
                        INSERT INTO WebUsers (email, google_id, full_name, created_at, is_active, last_login)
                        VALUES (?, ?, ?, ?, ?, ?)
                    ''', (email.strip().lower(), uid, full_name, created_at, 1, created_at))
                    conn.commit()
                user = get_web_user_by_email(email)
                
            g.user = user
        except Exception as db_err:
            logger.error(f"PostgreSQL user lookup failed in require_auth: {db_err}")
            return jsonify({"error": "Database error validating user session"}), 500
            
        return f(*args, **kwargs)
            
        return f(*args, **kwargs)
    return decorated

def require_premium(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        user = getattr(g, 'user', None)
        if not user:
            return jsonify({"error": "Authentication required"}), 401
            
        now = int(time.time())
        expiry = user.get('premium_expiry') or 0
        if expiry <= now:
            return jsonify({"error": "Premium subscription required to access this resource"}), 403
            
        return f(*args, **kwargs)
    return decorated

def require_auth_web(f):
    from flask import redirect
    @wraps(f)
    def decorated(*args, **kwargs):
        token = None
        auth_header = request.headers.get('Authorization')
        if auth_header and auth_header.startswith('Bearer '):
            token = auth_header.split(' ')[1]
            
        if not token:
            token = request.cookies.get('session_token')
        
        if not token:
            return redirect('/')
            
        try:
            # Symmetrically verify the Firebase ID Token
            decoded_token = _verify_firebase_token_cached(token)
            email = decoded_token.get("email")
            uid = decoded_token.get("uid")
            email_verified = bool(decoded_token.get("email_verified", False))
            
            if not email:
                return redirect('/')
                
            # Fetch user from PostgreSQL
            user = get_web_user_by_email(email)
            if user:
                existing_uid = user.get("google_id")
                if existing_uid and existing_uid != uid and not email_verified:
                    return redirect('/')
                database.record_web_last_login(user["id"])
            else:
                # Dynamically provision user record locally in PostgreSQL if they exist in Firebase but not in DB
                with database.db_session() as conn:
                    c = conn.cursor()
                    created_at = int(time.time())
                    full_name = decoded_token.get("name") or email.split("@")[0]
                    c.execute('''
                        INSERT INTO WebUsers (email, google_id, full_name, created_at, is_active, last_login)
                        VALUES (?, ?, ?, ?, ?, ?)
                    ''', (email.strip().lower(), uid, full_name, created_at, 1, created_at))
                    conn.commit()
                user = get_web_user_by_email(email)
                
            g.user = user
        except Exception as e:
            return redirect('/')
            
        return f(*args, **kwargs)
    return decorated

def require_premium_web(f):
    from flask import redirect
    @wraps(f)
    def decorated(*args, **kwargs):
        user = getattr(g, 'user', None)
        if not user:
            return redirect('/')
            
        now = int(time.time())
        expiry = user.get('premium_expiry') or 0
        if expiry <= now:
            return redirect('/')
            
        return f(*args, **kwargs)
    return decorated
