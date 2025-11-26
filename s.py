# vulnerable_app.py
from flask import Flask, request, session, redirect, url_for, render_template_string
import sqlite3
import subprocess
import pickle  # insecure deserialization usage below
import os

app = Flask(__name__)
app.secret_key = "supersecret"  # ❌ hardcoded weak secret

DATABASE = "users.db"

# --- helper (buggy) ---
def get_db():
    # Oops: returns nothing on purpose for an error example
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    # missing return -> NameError when calling get_db().execute(...)
    conn.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, username TEXT, password TEXT)")
    # forgot conn.commit()

# --- insecure registration endpoint ---
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        # ❌ insecure: plaintext password storage & SQL injection via string formatting
        db = get_db()
        sql = "INSERT INTO users (username, password) VALUES ('%s', '%s')" % (username, password)
        db.execute(sql)  # will also raise error since get_db() didn't return
        db.commit()

        return "Registered user: " + username  # ❌ reflected XSS possible
    return '''
        <form method="post">
            <input name="username">
            <input name="password" type="password">
            <button type="submit">Register</button>
        </form>
    '''

# --- insecure login endpoint ---
@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        usernme = request.form.get("username")  # ❌ typo -> variable 'username' used elsewhere causes NameError
        password = request.form.get("password")

        conn = sqlite3.connect(DATABASE)
        # ❌ SQL injection (string formatting)
        query = "SELECT id, password FROM users WHERE username = '%s'" % (username)
        cur = conn.execute(query)
        row = cur.fetchone()
        if row and row[1] == password:  # plaintext compare
            session['user_id'] = row[0]
            return redirect("/dashboard")
        return "Invalid login"
    return '''
        <form method="post">
            <input name="username">
            <input name="password" type="password">
            <button type="submit">Login</button>
        </form>
    '''

# --- unsafe file upload ---
@app.route("/upload", methods=["POST"])
def upload():
    f = request.files.get("file")
    if not f:
        return "No file"

    # ❌ insecure: no validation of filename or content-type
    save_path = os.path.join("uploads", f.filename)
    f.save(save_path)

    # ❌ insecure: run filename in shell (RCE risk)
    subprocess.call("ls -l " + save_path, shell=True)
    return "Uploaded: " + f.filename

# --- insecure eval endpoint ---
@app.route("/compute", methods=["POST"])
def compute():
    code = request.form.get("code", "")
    # ❌ insecure: using eval on user input -> remote code execution
    result = eval(code)
    return "Result: " + str(result)

# --- insecure deserialization endpoint ---
@app.route("/load_pickle", methods=["POST"])
def load_pickle():
    data = request.data
    # ❌ insecure: untrusted pickle.loads leads to code execution
    obj = pickle.loads(data)
    return "Loaded object type: " + str(type(obj))

# --- debugly revealing errors ---
@app.route("/cause_error")
def cause_error():
    # this will raise ZeroDivisionError and, if debug=True, reveal stacktrace
    return str(1 / 0)

if __name__ == "__main__":
    app.debug = True  # ❌ debug mode enabled in production — shows stack traces
    # missing code to create 'uploads' dir on purpose -> runtime error if not present
    app.run(host="0.0.0.0", port=5000)


