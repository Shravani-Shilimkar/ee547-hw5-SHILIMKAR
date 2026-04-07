# import os
# import time
# import jwt
# import boto3
# from functools import wraps
# from boto3.dynamodb.conditions import Key, Attr
# from flask import Flask, request, jsonify, redirect

# # ── App setup ────────────────────────────────────────────────────────────────

# app = Flask(__name__)

# START_TIME = time.time()
# SECRET_KEY = "your-secret-key"
# AWS_REGION = os.environ.get("AWS_REGION", "us-west-2")
# DYNAMODB_TABLE = os.environ.get("DYNAMODB_TABLE", "arxiv-papers")

# USERS = {
#     "admin": "secret",
#     "viewer": "readonly",
# }

# # ── Request counters ──────────────────────────────────────────────────────────

# request_counts = {
#     "total": 0,
#     "by_status": {},
# }


# def record(status_code: int):
#     request_counts["total"] += 1
#     key = str(status_code)
#     request_counts["by_status"][key] = request_counts["by_status"].get(key, 0) + 1


# # ── DynamoDB client ───────────────────────────────────────────────────────────

# dynamodb = boto3.resource("dynamodb", region_name=AWS_REGION)
# table = dynamodb.Table(DYNAMODB_TABLE)


# # ── JWT helpers ───────────────────────────────────────────────────────────────

# def create_token(username: str) -> str:
#     now = int(time.time())
#     payload = {
#         "sub": username,
#         "iat": now,
#         "exp": now + 3600,
#         "role": "admin",
#     }
#     return jwt.encode(payload, SECRET_KEY, algorithm="HS256")


# def require_auth(f):
#     @wraps(f)
#     def decorated(*args, **kwargs):
#         auth_header = request.headers.get("Authorization", "")
#         if not auth_header.startswith("Bearer "):
#             record(401)
#             return jsonify({"error": "Missing or malformed Authorization header"}), 401
#         token = auth_header[len("Bearer "):]
#         try:
#             jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
#         except jwt.ExpiredSignatureError:
#             record(401)
#             return jsonify({"error": "Token has expired"}), 401
#         except jwt.InvalidTokenError:
#             record(401)
#             return jsonify({"error": "Invalid token"}), 401
#         return f(*args, **kwargs)
#     return decorated


# # ── Helpers ───────────────────────────────────────────────────────────────────

# def fmt_paper_summary(item: dict) -> dict:
#     return {
#         "arxiv_id": item.get("arxiv_id"),
#         "title": item.get("title"),
#         "authors": item.get("authors", []),
#         "published": item.get("published"),
#     }


# def fmt_paper_full(item: dict) -> dict:
#     return {
#         "arxiv_id": item.get("arxiv_id"),
#         "title": item.get("title"),
#         "authors": item.get("authors", []),
#         "abstract": item.get("abstract", ""),
#         "categories": item.get("categories", []),
#         "published": item.get("published"),
#     }


# # ── Unprotected endpoints ─────────────────────────────────────────────────────

# @app.route("/api/stats")
# def stats():
#     resp = jsonify({
#         "status": "healthy",
#         "uptime_seconds": round(time.time() - START_TIME),
#         "region": AWS_REGION,
#         "table": DYNAMODB_TABLE,
#         "requests": {
#             "total": request_counts["total"],
#             "by_status": request_counts["by_status"],
#         },
#     })
#     record(200)
#     return resp, 200


# @app.route("/api/login", methods=["POST"])
# def login():
#     body = request.get_json(silent=True) or {}
#     username = body.get("username")
#     password = body.get("password")

#     if not username or not password or USERS.get(username) != password:
#         record(401)
#         return jsonify({"error": "Invalid credentials"}), 401

#     token = create_token(username)
#     record(200)
#     return jsonify({"token": token, "expires_in": 3600}), 200


# # ── Protected endpoints ───────────────────────────────────────────────────────

# @app.route("/api/papers")
# @require_auth
# def papers_by_category():
#     category = request.args.get("category")
#     limit = int(request.args.get("limit", 20))

#     if not category:
#         record(400)
#         return jsonify({"error": "Missing required parameter: category"}), 400

#     try:
#         resp = table.query(
#             KeyConditionExpression=Key("category").eq(category),
#             ScanIndexForward=False,
#             Limit=limit,
#         )
#         papers = [fmt_paper_summary(i) for i in resp.get("Items", [])]
#     except Exception as e:
#         record(500)
#         return jsonify({"error": str(e)}), 500

#     record(200)
#     return jsonify({"category": category, "papers": papers, "count": len(papers)}), 200


# @app.route("/api/papers/author/<path:author_name>")
# @require_auth
# def papers_by_author(author_name):
#     try:
#         resp = table.query(
#             IndexName="AuthorIndex",
#             KeyConditionExpression=Key("author").eq(author_name),
#         )
#         papers = [fmt_paper_summary(i) for i in resp.get("Items", [])]
#     except Exception as e:
#         record(500)
#         return jsonify({"error": str(e)}), 500

#     record(200)
#     return jsonify({"author": author_name, "papers": papers, "count": len(papers)}), 200


# @app.route("/api/papers/search")
# @require_auth
# def papers_search():
#     category = request.args.get("category")
#     start = request.args.get("start")
#     end = request.args.get("end")

#     if not category or not start or not end:
#         record(400)
#         return jsonify({"error": "Missing required parameters: category, start, end"}), 400

#     try:
#         resp = table.query(
#             KeyConditionExpression=(
#                 Key("category").eq(category) &
#                 Key("published").between(start, end)
#             ),
#         )
#         papers = [fmt_paper_summary(i) for i in resp.get("Items", [])]
#     except Exception as e:
#         record(500)
#         return jsonify({"error": str(e)}), 500

#     record(200)
#     return jsonify({
#         "category": category,
#         "start": start,
#         "end": end,
#         "papers": papers,
#         "count": len(papers),
#     }), 200


# @app.route("/api/papers/keyword/<path:keyword>")
# @require_auth
# def papers_by_keyword(keyword):
#     limit = int(request.args.get("limit", 20))

#     try:
#         resp = table.query(
#             IndexName="KeywordIndex",
#             KeyConditionExpression=Key("keyword").eq(keyword),
#             Limit=limit,
#         )
#         papers = [fmt_paper_summary(i) for i in resp.get("Items", [])]
#     except Exception as e:
#         record(500)
#         return jsonify({"error": str(e)}), 500

#     record(200)
#     return jsonify({"keyword": keyword, "papers": papers, "count": len(papers)}), 200


# @app.route("/api/papers/<arxiv_id>/arxiv")
# def arxiv_redirect(arxiv_id):
#     # Verify paper exists first
#     try:
#         resp = table.query(
#             IndexName="PaperIdIndex",
#             KeyConditionExpression=Key("arxiv_id").eq(arxiv_id),
#         )
#         items = resp.get("Items", [])
#     except Exception as e:
#         record(500)
#         return jsonify({"error": str(e)}), 500

#     if not items:
#         record(404)
#         return jsonify({"error": "Paper not found", "arxiv_id": arxiv_id}), 404

#     record(302)
#     return redirect(f"https://arxiv.org/abs/{arxiv_id}", code=302)


# @app.route("/api/papers/<arxiv_id>")
# @require_auth
# def paper_by_id(arxiv_id):
#     try:
#         resp = table.query(
#             IndexName="PaperIdIndex",
#             KeyConditionExpression=Key("arxiv_id").eq(arxiv_id),
#         )
#         items = resp.get("Items", [])
#     except Exception as e:
#         record(500)
#         return jsonify({"error": str(e)}), 500

#     if not items:
#         record(404)
#         return jsonify({"error": "Paper not found", "arxiv_id": arxiv_id}), 404

#     record(200)
#     return jsonify(fmt_paper_full(items[0])), 200


# # ── Dev entry point ───────────────────────────────────────────────────────────

# if __name__ == "__main__":
#     app.run(host="0.0.0.0", port=8080, debug=True)



import os
import time
import jwt
import boto3
from functools import wraps
from boto3.dynamodb.conditions import Key, Attr
from flask import Flask, request, jsonify, redirect

# ── App setup ────────────────────────────────────────────────────────────────

app = Flask(__name__)

START_TIME = time.time()
SECRET_KEY = "your-secret-key"
AWS_REGION = os.environ.get("AWS_REGION", "us-west-2")
DYNAMODB_TABLE = os.environ.get("DYNAMODB_TABLE", "arxiv-papers")

USERS = {
    "admin": "secret",
    "viewer": "readonly",
}

# ── Request counters ──────────────────────────────────────────────────────────

request_counts = {
    "total": 0,
    "by_status": {},
}


def record(status_code: int):
    request_counts["total"] += 1
    key = str(status_code)
    request_counts["by_status"][key] = request_counts["by_status"].get(key, 0) + 1


# ── DynamoDB client ───────────────────────────────────────────────────────────

dynamodb = boto3.resource("dynamodb", region_name=AWS_REGION)
table = dynamodb.Table(DYNAMODB_TABLE)


# ── JWT helpers ───────────────────────────────────────────────────────────────

def create_token(username: str) -> str:
    now = int(time.time())
    payload = {
        "sub": username,
        "iat": now,
        "exp": now + 3600,
        "role": "admin",
    }
    return jwt.encode(payload, SECRET_KEY, algorithm="HS256")


def require_auth(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            record(401)
            return jsonify({"error": "Missing or malformed Authorization header"}), 401
        token = auth_header[len("Bearer "):]
        try:
            jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
        except jwt.ExpiredSignatureError:
            record(401)
            return jsonify({"error": "Token has expired"}), 401
        except jwt.InvalidTokenError:
            record(401)
            return jsonify({"error": "Invalid token"}), 401
        return f(*args, **kwargs)
    return decorated


# ── Helpers ───────────────────────────────────────────────────────────────────

def fmt_paper_summary(item: dict) -> dict:
    return {
        "arxiv_id": item.get("arxiv_id"),
        "title": item.get("title"),
        "authors": item.get("authors", []),
        "published": item.get("published"),
    }


def fmt_paper_full(item: dict) -> dict:
    return {
        "arxiv_id": item.get("arxiv_id"),
        "title": item.get("title"),
        "authors": item.get("authors", []),
        "abstract": item.get("abstract", ""),
        "categories": item.get("categories", []),
        "published": item.get("published"),
    }


# ── Unprotected endpoints ─────────────────────────────────────────────────────

@app.route("/api/stats")
def stats():
    resp = jsonify({
        "status": "healthy",
        "uptime_seconds": round(time.time() - START_TIME),
        "region": AWS_REGION,
        "table": DYNAMODB_TABLE,
        "requests": {
            "total": request_counts["total"],
            "by_status": request_counts["by_status"],
        },
    })
    record(200)
    return resp, 200


@app.route("/api/login", methods=["POST"])
def login():
    body = request.get_json(silent=True) or {}
    username = body.get("username")
    password = body.get("password")

    if not username or not password or USERS.get(username) != password:
        record(401)
        return jsonify({"error": "Invalid credentials"}), 401

    token = create_token(username)
    record(200)
    return jsonify({"token": token, "expires_in": 3600}), 200


# ── Protected endpoints ───────────────────────────────────────────────────────

@app.route("/api/papers")
@require_auth
def papers_by_category():
    category = request.args.get("category")
    limit = int(request.args.get("limit", 20))

    if not category:
        record(400)
        return jsonify({"error": "Missing required parameter: category"}), 400

    try:
        resp = table.query(
            KeyConditionExpression=Key("PK").eq(f"CATEGORY#{category}"),
            ScanIndexForward=False,
            Limit=limit,
        )
        papers = [fmt_paper_summary(i) for i in resp.get("Items", [])]
    except Exception as e:
        record(500)
        return jsonify({"error": str(e)}), 500

    record(200)
    return jsonify({"category": category, "papers": papers, "count": len(papers)}), 200


@app.route("/api/papers/author/<path:author_name>")
@require_auth
def papers_by_author(author_name):
    try:
        resp = table.query(
            IndexName="AuthorIndex",
            KeyConditionExpression=Key("GSI1PK").eq(f"AUTHOR#{author_name}"),
        )
        papers = [fmt_paper_summary(i) for i in resp.get("Items", [])]
    except Exception as e:
        record(500)
        return jsonify({"error": str(e)}), 500

    record(200)
    return jsonify({"author": author_name, "papers": papers, "count": len(papers)}), 200


@app.route("/api/papers/search")
@require_auth
def papers_search():
    category = request.args.get("category")
    start = request.args.get("start")
    end = request.args.get("end")

    if not category or not start or not end:
        record(400)
        return jsonify({"error": "Missing required parameters: category, start, end"}), 400

    try:
        resp = table.query(
            KeyConditionExpression=(
                Key("PK").eq(f"CATEGORY#{category}") &
                Key("SK").between(start, end)
            ),
        )
        papers = [fmt_paper_summary(i) for i in resp.get("Items", [])]
    except Exception as e:
        record(500)
        return jsonify({"error": str(e)}), 500

    record(200)
    return jsonify({
        "category": category,
        "start": start,
        "end": end,
        "papers": papers,
        "count": len(papers),
    }), 200


@app.route("/api/papers/keyword/<path:keyword>")
@require_auth
def papers_by_keyword(keyword):
    limit = int(request.args.get("limit", 20))

    try:
        resp = table.query(
            IndexName="KeywordIndex",
            KeyConditionExpression=Key("GSI1PK").eq(f"KEYWORD#{keyword}"),
            Limit=limit,
        )
        papers = [fmt_paper_summary(i) for i in resp.get("Items", [])]
    except Exception as e:
        record(500)
        return jsonify({"error": str(e)}), 500

    record(200)
    return jsonify({"keyword": keyword, "papers": papers, "count": len(papers)}), 200


@app.route("/api/papers/<arxiv_id>/arxiv")
def arxiv_redirect(arxiv_id):
    # Verify paper exists first
    try:
        resp = table.query(
            IndexName="PaperIdIndex",
            KeyConditionExpression=Key("arxiv_id").eq(arxiv_id),
        )
        items = resp.get("Items", [])
    except Exception as e:
        record(500)
        return jsonify({"error": str(e)}), 500

    if not items:
        record(404)
        return jsonify({"error": "Paper not found", "arxiv_id": arxiv_id}), 404

    record(302)
    return redirect(f"https://arxiv.org/abs/{arxiv_id}", code=302)


@app.route("/api/papers/<arxiv_id>")
@require_auth
def paper_by_id(arxiv_id):
    try:
        resp = table.query(
            IndexName="PaperIdIndex",
            KeyConditionExpression=Key("arxiv_id").eq(arxiv_id),
        )
        items = resp.get("Items", [])
    except Exception as e:
        record(500)
        return jsonify({"error": str(e)}), 500

    if not items:
        record(404)
        return jsonify({"error": "Paper not found", "arxiv_id": arxiv_id}), 404

    record(200)
    return jsonify(fmt_paper_full(items[0])), 200


# ── Dev entry point ───────────────────────────────────────────────────────────

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080, debug=True)